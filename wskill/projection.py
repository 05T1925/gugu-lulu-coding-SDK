"""投影：把选中的物料落成 Agent 宿主读得到的文件。

在目标根目录（物料仓本身，或 ``--target`` 指定的项目）生成::

    .agents/skills/<名>/        选中且 visible 的 Skill：SKILL.md 是带标记的副本，其余条目软链回源目录
    AGENTS.gen.md              选中的包说明，按包 ID 排序拼接，每段注明来源
    RULES.gen.md               选中且 visible 的 Rule 索引（强度 | 描述 | 源文件）
    DOCS.gen.md                选中且 visible 的 Doc 索引（描述 | 源文件）
    .claude/skills、.codex/skills  指向 .agents/skills 的软链（不存在才建）
    .wskill/fingerprint.json   上次投影的输入指纹

安全规则：

- 生成物带 ``<!-- wskill 生成`` 标记；只更新、删除自己生成的东西。
- 目标位置有 Git 跟踪的文件、用户自己的目录或软链时，跳过并报诊断，绝不覆盖。
- 同名 Skill：按包 ID 升序用第一份，其余报 warning（投影不断供）。
- 零注入：Skill 副本写 ``disable-model-invocation: true`` 和 Codex 的
  ``policy.allow_implicit_invocation: false``；不生成三份 .gen.md。
- 指纹只算投影读到的输入；没变就不重投（``--if-changed``）。投影格式变了改 SEED。
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from wskill.common import Diagnostic, ensure_dir

SEED = "wskill:projection:1"
MARK = "<!-- wskill 生成"
HOST_LINKS = (".claude/skills", ".codex/skills")


def _marker(source: str) -> str:
    return f"{MARK}，直接改会被覆盖，去改源文件 {source} -->"


INDEX_MARKER = f"{MARK}，直接改会被覆盖，去改 packages/ 里的源文件 -->"


def is_generated(text: str | None) -> bool:
    return bool(text) and any(line.startswith(MARK) for line in text.splitlines()[:40])


def _tracked(target: Path) -> set[str]:
    completed = subprocess.run(
        ["git", "-C", str(target), "ls-files", "-z", "--", ".agents", "AGENTS.gen.md", "RULES.gen.md",
         "DOCS.gen.md", ".claude/skills", ".codex/skills"],
        capture_output=True, text=True, check=False)
    return set(filter(None, completed.stdout.split("\0"))) if completed.returncode == 0 else set()


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _cell(value: Any) -> str:
    return str(value).strip().replace("|", "\\|").replace("\r\n", "<br>").replace("\n", "<br>")


def _link(root: Path, target: Path, source: str) -> str:
    absolute = (root / source).resolve()
    try:
        return os.path.relpath(absolute, target.resolve()).replace(os.sep, "/").replace(" ", "%20")
    except ValueError:
        return absolute.as_posix()


def index_text(kind: str, rows: list[dict[str, Any]], root: Path, target: Path) -> str:
    lines = [INDEX_MARKER]
    if kind == "rule":
        lines += ["| 强度 | 描述 | 源文件 |", "| --- | --- | --- |"]
        for row in rows:
            lines.append(f"| {_cell(row['level'])} | {_cell(row['description'])} | "
                         f"[{row['package']}/{row['key']}]({_link(root, target, row['path'])}) |")
    else:
        lines += ["| 描述 | 源文件 |", "| --- | --- |"]
        for row in rows:
            lines.append(f"| {_cell(row['description'])} | [{row['package']}/{row['key']}]({_link(root, target, row['path'])}) |")
    return "\n".join(lines) + "\n"


def _skill_text(text: str, source: str, zero: bool) -> str:
    lines = text.splitlines(keepends=True)
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    header = lines[1:end]
    if zero:
        header = [ln for ln in header if not ln.startswith("disable-model-invocation:")]
        header.append("disable-model-invocation: true\n")
    if header and not header[-1].endswith("\n"):
        header[-1] += "\n"
    return "---\n" + "".join(header) + "---\n" + _marker(source) + "\n" + "".join(lines[end + 1:])


def _zero_policy(text: str) -> str:
    out, done = [], False
    for line in text.splitlines():
        if line.strip().startswith("allow_implicit_invocation:"):
            out.append(line[: len(line) - len(line.lstrip())] + "allow_implicit_invocation: false")
            done = True
        else:
            out.append(line)
    if not done:
        if any(line.startswith("policy:") for line in out):
            index = next(i for i, line in enumerate(out) if line.startswith("policy:"))
            out.insert(index + 1, "  allow_implicit_invocation: false")
        else:
            out += ["policy:", "  allow_implicit_invocation: false"]
    return "\n".join(out) + "\n"


def _tree_signature(path: Path) -> list[Any]:
    entries = []
    for current, dirs, files in os.walk(path, followlinks=False):
        dirs.sort()
        rel_dir = os.path.relpath(current, path)
        for name in sorted(dirs + files):
            full = Path(current) / name
            rel = os.path.join(rel_dir, name)
            if full.is_symlink():
                entries.append((rel, "link", os.readlink(full)))
                if name in dirs:
                    dirs.remove(name)
            elif full.is_file():
                entries.append((rel, "file", hashlib.sha256(full.read_bytes()).hexdigest()))
    return entries


def fingerprint(root: Path, rows: list[dict[str, Any]], zero: bool, config_docs: list[Any]) -> str:
    """指纹只算投影读到的输入：两层 harness、零注入、选中物料行、可见 Skill 的 SKILL.md 原文与顶层条目名。"""
    digest = hashlib.sha256(SEED.encode())
    digest.update(json.dumps(config_docs, sort_keys=True, ensure_ascii=False).encode())
    digest.update(json.dumps(["zero", zero]).encode())
    for row in sorted(rows, key=lambda r: (r["kind"], r["package"] or "", r["key"])):
        if not row["include"]:
            continue
        digest.update(json.dumps(row, sort_keys=True, ensure_ascii=False).encode())
        source = root / row["path"]
        if row["kind"] == "skill" and row["visibility"] == "visible":
            digest.update(source.read_bytes() if source.is_file() else b"<missing>")
            directory = source.parent
            digest.update(json.dumps(sorted(os.listdir(directory)) if directory.is_dir() else None).encode())
            if zero:
                policy = directory / "agents" / "openai.yaml"
                digest.update(policy.read_bytes() if policy.is_file() else b"")
        elif row["kind"] == "agents-md":
            digest.update(source.read_bytes() if source.is_file() else b"<missing>")
    return digest.hexdigest()


def read_fingerprint(target: Path) -> dict[str, Any]:
    path = target / ".wskill" / "fingerprint.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_fingerprint(target: Path, value: dict[str, Any]) -> None:
    path = target / ".wskill" / "fingerprint.json"
    ensure_dir(path.parent)
    tmp = path.with_suffix(f".{uuid.uuid4().hex}.tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def project(root: Path, target: Path, rows: list[dict[str, Any]], zero: bool = False) -> tuple[dict[str, list[str]], list[Diagnostic]]:
    """执行投影，返回 (变化清单, 诊断)。单项失败只跳过它自己。"""
    root, target = root.resolve(), target.resolve()
    result: dict[str, list[str]] = {"created": [], "updated": [], "removed": [], "unchanged": []}
    diags: list[Diagnostic] = []
    tracked = _tracked(target)

    def is_tracked(rel: str) -> bool:
        return any(t == rel or t.startswith(rel + "/") for t in tracked)

    skills_dir = target / ".agents" / "skills"
    for part in (target / ".agents", skills_dir):
        if part.is_symlink() or (part.exists() and not part.is_dir()):
            return result, [Diagnostic(str(part.relative_to(target)), "PROJECTION_DIR",
                                       "投影目录必须是普通目录，不能是软链或文件；挪走后再 apply", level="error")]
        ensure_dir(part)

    for host in HOST_LINKS:
        link = target / host
        expected = os.path.relpath(skills_dir, link.parent)
        if link.is_symlink():
            if (link.parent / os.readlink(link)).resolve() == skills_dir.resolve():
                result["unchanged"].append(host)
            else:
                diags.append(Diagnostic(host, "HOST_LINK", "这里已是指向别处的软链，未覆盖", level="warning"))
        elif link.exists():
            diags.append(Diagnostic(host, "HOST_LINK", "这里已有目录或文件（宿主自己的 Skill），未覆盖；"
                                    "宿主仍能读到 .agents/skills 的需另行配置", level="warning"))
        else:
            ensure_dir(link.parent)
            link.symlink_to(expected, target_is_directory=True)
            result["created"].append(host)

    wanted: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if row["kind"] == "skill" and row["include"] and row["visibility"] == "visible":
            wanted.setdefault(row["key"], []).append(row)

    for name, sources in sorted(wanted.items()):
        sources.sort(key=lambda r: r["package"])
        rel = f".agents/skills/{name}"
        if len(sources) > 1:
            diags.append(Diagnostic(rel, "SKILL_NAME_DUP", f"Skill 重名：{', '.join(r['path'] for r in sources)}；"
                                    f"先用了 {sources[0]['package']} 包那份，尽快改名或取消多余的", level="warning"))
        row = sources[0]
        dest = target / rel
        try:
            if is_tracked(rel):
                raise RuntimeError("这里有 Git 跟踪的文件，未覆盖")
            if dest.is_symlink() or (dest.exists() and not (dest.is_dir() and is_generated(_read(dest / "SKILL.md")))):
                raise RuntimeError("这里有用户自己的 Skill（不是 wskill 生成的），未覆盖；改名或取消这份的 visible")
            source_dir = (root / row["path"]).parent.resolve()
            temp = skills_dir / f".tmp-{uuid.uuid4().hex}"
            temp.mkdir()
            try:
                for entry in sorted(os.listdir(source_dir)):
                    if entry == "SKILL.md" or (zero and entry == "agents"):
                        continue
                    os.symlink(os.path.relpath(source_dir / entry, dest), temp / entry)
                if zero:
                    (temp / "agents").mkdir()
                    origin = source_dir / "agents"
                    if origin.is_dir():
                        for entry in sorted(os.listdir(origin)):
                            if entry != "openai.yaml":
                                os.symlink(os.path.relpath(origin / entry, dest / "agents"), temp / "agents" / entry)
                    (temp / "agents" / "openai.yaml").write_text(
                        _zero_policy(_read(origin / "openai.yaml") or ""), encoding="utf-8")
                (temp / "SKILL.md").write_text(
                    _skill_text((root / row["path"]).read_text(encoding="utf-8"), row["path"], zero), encoding="utf-8")
                if dest.exists() and _tree_signature(temp) == _tree_signature(dest):
                    result["unchanged"].append(rel)
                else:
                    existed = dest.exists()
                    if existed:
                        old = skills_dir / f".old-{uuid.uuid4().hex}"
                        os.replace(dest, old)
                        os.replace(temp, dest)
                        shutil.rmtree(old)
                    else:
                        os.replace(temp, dest)
                    result["updated" if existed else "created"].append(rel)
            finally:
                if temp.exists():
                    shutil.rmtree(temp)
        except (OSError, RuntimeError) as error:
            diags.append(Diagnostic(rel, "PROJECTION_SKIPPED", str(error), level="warning"))

    for entry in sorted(os.listdir(skills_dir)):
        path = skills_dir / entry
        rel = f".agents/skills/{entry}"
        if entry in wanted or entry.startswith(".") or is_tracked(rel) or path.is_symlink() or not path.is_dir():
            continue
        if is_generated(_read(path / "SKILL.md")):
            shutil.rmtree(path)
            result["removed"].append(rel)

    selected = {
        "AGENTS.gen.md": [r for r in rows if r["kind"] == "agents-md" and r["include"]],
        "RULES.gen.md": [r for r in rows if r["kind"] == "rule" and r["include"] and r["visibility"] == "visible"],
        "DOCS.gen.md": [r for r in rows if r["kind"] == "doc" and r["include"] and r["visibility"] == "visible"],
    }
    for name, items in selected.items():
        path = target / name
        try:
            if path.is_symlink():
                raise RuntimeError("这个位置是软链，未覆盖")
            previous = _read(path)
            if is_tracked(name) or (previous is not None and not previous.startswith(MARK)):
                raise RuntimeError("这个位置是 Git 跟踪的文件，或者不是 wskill 生成的，未覆盖")
            items = [] if zero else items
            if not items:
                if previous is not None:
                    path.unlink()
                    result["removed"].append(name)
                continue
            if name == "AGENTS.gen.md":
                parts = [INDEX_MARKER, ""]
                for row in sorted(items, key=lambda r: r["package"]):
                    body = (root / row["path"]).read_text(encoding="utf-8")
                    parts.append(f"<!-- 来源：{row['path']} -->\n{body.rstrip()}\n")
                text = "\n".join(parts)
            else:
                text = index_text("rule" if name == "RULES.gen.md" else "doc",
                                  sorted(items, key=lambda r: (r["package"], r["key"])), root, target)
            if previous == text:
                result["unchanged"].append(name)
            else:
                path.write_text(text, encoding="utf-8")
                result["created" if previous is None else "updated"].append(name)
        except (OSError, RuntimeError) as error:
            diags.append(Diagnostic(name, "PROJECTION_SKIPPED", str(error), level="warning"))
    return result, diags
