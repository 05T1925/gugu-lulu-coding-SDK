"""从一次改动的 diff 反推任务画像（``wskill profile --diff``）。

设计原则：**宁缺勿滥**。推错一个动作会多出一堆无关规则，比少推一个动作更伤使用者。

- 路径信号：迁移脚本、proto、桥接层、prompt 文件、DAO、配置等，见 ``spec/profile-signals.json``。
- 内容信号：diff 新增行（或删除行）里出现的 DDL、序列化落库、重试框架、锁、消息监听等。
- 每个推断都带证据：哪个文件、哪一行、哪条信号。``certain`` 直接进画像，``suggest`` 只列进补丁。
- 反推结果过词表：推出词表外的取值直接报错，不静默塞进画像。

不做的事：不按「通用动作继承所有具体动作」展开，不改用户画像文件。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from wskill.common import Diagnostic, run_git
from wskill.signals import Signal, SignalTable, match_glob

CONTEXT = 24  # diff 的上下文行数：near 信号要在同一个 hunk 里看到落库


@dataclass
class DiffLine:
    kind: str  # add / del / ctx
    text: str
    new_no: int | None


@dataclass
class Hunk:
    header: str
    lines: list[DiffLine] = field(default_factory=list)

    def after(self, index: int, window: int) -> list[DiffLine]:
        """改动行之后的改动后内容（不含删除行），用于 near 证据。"""
        out = []
        for line in self.lines[index + 1:]:
            if line.kind == "del":
                continue
            out.append(line)
            if len(out) >= window:
                break
        return out


@dataclass
class ChangedFile:
    path: str
    status: str = "M"  # A / M / D
    hunks: list[Hunk] = field(default_factory=list)


@dataclass
class Finding:
    signal: str
    confidence: str
    operations: list[str]
    path: str
    line: int | None
    why: str
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"signal": self.signal, "confidence": self.confidence, "operations": self.operations,
                "path": self.path, "line": self.line, "why": self.why, "detail": self.detail}

    def evidence(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"{where}（{self.signal}）{self.detail}"


def parse_diff(text: str) -> list[ChangedFile]:
    files: list[ChangedFile] = []
    current: ChangedFile | None = None
    hunk: Hunk | None = None
    new_no = 0
    for raw in text.splitlines():
        if raw.startswith("diff --git "):
            match = re.search(r" b/(.*)$", raw)
            current = ChangedFile(match.group(1) if match else raw)
            files.append(current)
            hunk = None
            continue
        if current is None:
            continue
        if raw.startswith("new file mode"):
            current.status = "A"
            continue
        if raw.startswith("deleted file mode"):
            current.status = "D"
            continue
        if raw.startswith("rename to "):
            current.path = raw[len("rename to "):].strip()
            continue
        if raw.startswith("+++ "):
            path = raw[4:].strip()
            if path.startswith("b/"):
                current.path = path[2:]
            continue
        if raw.startswith("@@"):
            hunk = Hunk(raw)
            current.hunks.append(hunk)
            match = re.search(r"\+(\d+)", raw)
            new_no = int(match.group(1)) if match else 0
            continue
        if hunk is None or not raw:
            continue
        marker, body = raw[0], raw[1:]
        if marker == "+":
            hunk.lines.append(DiffLine("add", body, new_no))
            new_no += 1
        elif marker == "-":
            hunk.lines.append(DiffLine("del", body, None))
        elif marker == " ":
            hunk.lines.append(DiffLine("ctx", body, new_no))
            new_no += 1
    return files


def untracked_diff(root: Path) -> str:
    """未跟踪文件没有 diff，按「整文件新增」渲染，和 git diff 的输出同构。"""
    names = run_git(root, ["ls-files", "--others", "--exclude-standard"], check=False).splitlines()
    chunks = []
    for name in filter(None, names):
        path = root / name
        if not path.is_file() or path.is_symlink():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        lines = text.splitlines()
        body = "\n".join("+" + line for line in lines)
        chunks.append(f"diff --git a/{name} b/{name}\nnew file mode 100644\n--- /dev/null\n+++ b/{name}\n"
                      f"@@ -0,0 +1,{len(lines)} @@\n{body}\n")
    return "\n".join(chunks)


def load_diff(root: Path, spec: str | None) -> str:
    """``spec`` 为空：未提交改动（含未跟踪文件）；否则原样交给 ``git diff``（支持 A..B、A...B、单个提交）。"""
    if spec:
        return run_git(root, ["diff", f"--unified={CONTEXT}", "--no-color", "--no-ext-diff", "--text", spec])
    tracked = run_git(root, ["diff", f"--unified={CONTEXT}", "--no-color", "--no-ext-diff", "--text", "HEAD"],
                      check=False)
    return tracked + "\n" + untracked_diff(root)


# ---------------------------------------------------------------- 推断

def language_of(table: SignalTable, path: str) -> str | None:
    return table.languages.get(Path(path).suffix.lower())


def _path_findings(table: SignalTable, files: Iterable[ChangedFile]) -> list[Finding]:
    out = []
    for item in files:
        for signal in table.signals:
            if signal.kind != "path" or not signal.matches_path(item.path):
                continue
            out.append(Finding(signal.id, signal.confidence, signal.operations, item.path, None,
                               signal.why, f"文件{item.status}，路径命中 {signal.globs[0]}"))
    return out


def _content_findings(table: SignalTable, files: Iterable[ChangedFile]) -> list[Finding]:
    out = []
    for item in files:
        is_test = table.is_test_file(item.path)
        for signal in table.signals:
            if signal.kind != "content":
                continue
            if signal.files and not any(match_glob(item.path, g) for g in signal.files):
                continue
            if signal.skip_tests and is_test:
                continue
            try:
                pattern = re.compile(signal.match, signal.flags)
            except re.error:
                continue
            for hunk in item.hunks:
                for index, line in enumerate(hunk.lines):
                    if signal.on == "added" and line.kind != "add":
                        continue
                    if signal.on == "any" and line.kind == "ctx":
                        continue
                    if line.kind == "ctx":
                        continue
                    match = pattern.search(line.text)
                    if not match:
                        continue
                    finding = Finding(signal.id, signal.confidence, signal.operations, item.path,
                                      line.new_no, signal.why,
                                      f"改动行命中 {signal.match[:40]}")
                    if signal.near:
                        ok, detail = _near_ok(hunk, index, signal, match)
                        if not ok:
                            continue
                        finding.detail = detail
                    out.append(finding)
    return out


def _near_ok(hunk: Hunk, index: int, signal: Signal, match: re.Match[str]) -> tuple[bool, str]:
    """窗口内的后续证据。``{var}`` 换成改动行赋值左边的变量名：只有改动值真的进了被存对象才算数。"""
    after = hunk.after(index, signal.window)
    variable = ""
    if signal.require_assignment_reuse:
        variable = match.group(1) if match.groups() else ""
        if not variable:
            return False, ""
    details = []
    for item in signal.near:
        pattern = item["pattern"].replace("{var}", re.escape(variable) if variable else "")
        found = next((l for l in after if re.search(pattern, l.text, signal.flags)), None)
        if found is None:
            return False, ""
        details.append(f"{item.get('label', '后续证据')} @ {found.new_no}")
    if variable:
        details.insert(0, f"变量 {variable}")
    return True, "；".join(details)


def analyze(table: SignalTable, files: list[ChangedFile]) -> dict[str, Any]:
    files = [f for f in files if not any(match_glob(f.path, g) for g in table.exclude_files)]
    findings = _path_findings(table, files) + _content_findings(table, files)
    languages = sorted({lang for item in files if (lang := language_of(table, item.path))})
    certain: list[str] = []
    for finding in findings:
        if finding.confidence != "certain":
            continue
        for op in finding.operations:
            if op not in certain:
                certain.append(op)
    if any(Path(item.path).suffix.lower() in table.code_extensions for item in files):
        if "code-change" not in certain:
            certain.insert(0, "code-change")
    # 同一处改动若已有确定项，就不再就同一动作给「建议」：严格版命中后宽松版不再重复报
    certain_spots = {(f.path, f.line, op) for f in findings if f.confidence == "certain" for op in f.operations}
    findings = [f for f in findings if f.confidence == "certain"
                or not any((f.path, f.line, op) in certain_spots for op in f.operations)]
    suggestions: dict[str, list[Finding]] = {}
    for finding in findings:
        if finding.confidence != "suggest":
            continue
        for op in finding.operations:
            if (finding.path, finding.line, op) in certain_spots:
                continue
            suggestions.setdefault(op, []).append(finding)
    return {"files": [{"path": f.path, "status": f.status} for f in files],
            "languages": languages,
            "certain": certain,
            "findings": findings,
            "suggestions": suggestions}


def merge(base: dict[str, Any], operations: Iterable[str], languages: Iterable[str]) -> dict[str, Any]:
    """把推断出的取值并进画像；不动 base 里的其他维度，也不改用户的文件。"""
    out = dict(base)
    for key, values in (("operations", list(operations)), ("languages", list(languages))):
        if not values:
            continue
        existing = out.get(key)
        listed = [existing] if isinstance(existing, str) else list(existing or [])
        for value in values:
            if value not in listed:
                listed.append(value)
        out[key] = listed
    return out


def check_values(vocab: Any, operations: Iterable[str], languages: Iterable[str]) -> list[Diagnostic]:
    diags = []
    for dim, values in (("operations", operations), ("languages", languages)):
        for value in values:
            if vocab.loaded and value not in vocab.values(dim):
                diags.append(Diagnostic("profile", "PROFILE_VALUE_UNKNOWN",
                                        f"反推出的 {dim}.{value} 不在词表里，已丢弃（请修信号表）"))
    return diags
