"""验证门禁：按改动路径选检查项，逐项执行，输出结构化报告。

配置文件 ``.wskill/gate.json``::

    {
      "version": 1,
      "checks": [
        {"name": "单元测试", "kind": "unit", "command": "python3 -m unittest -q",
         "paths": ["src/**", "tests/**"], "timeout": 600},
        {"name": "敏感信息", "kind": "metric", "command": "wskill scan --since {base}",
         "needs_base": true}
      ],
      "unchecked": [{"paths": ["docs/**"], "why": "纯文档，不影响运行"}]
    }

规则（照搬成熟 CI 的做法）：

1. 没写 ``paths`` 的检查每次都跑；写了的只在改动命中时跑，``!`` 开头的排除优先。
2. 一个改动文件命中过任一检查的包含规则，或登记在 ``unchecked`` 里，才算「判过」。
   有没判过的文件就全跑，并点名最多 5 个，免得漏查。
3. 没有 base（不在 Git 里、ref 不存在）时全跑；``--all`` 强制全跑。
4. 跳过要说出来：每个没跑的检查都写明原因。
5. ``skip_if_failed: true`` 的检查在前面已有失败时跳过，整次结果仍是失败。
6. 不为了让它过而放宽：门禁只报告，不改阈值、不重试盖住失败。

``kind`` 只用来分类展示：unit（单元测试）、e2e（端到端）、metric（有量化阈值）、
static（类型/静态检查）、soft（软性检查，结果给人看）。
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from wskill.common import Diagnostic, ensure_dir, run_git

KINDS = ("unit", "e2e", "metric", "static", "soft")
DEFAULT_TIMEOUT = 600
TAIL_LINES = 30
MAX_UNJUDGED = 5


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    """gitignore 风格：不含 / 的模式匹配任意层级的文件名；``**`` 跨目录，``*`` 不跨目录。"""
    anchored = "/" in pattern.rstrip("/")
    pattern = pattern.lstrip("/")
    if pattern.endswith("/"):
        pattern += "**"
    out = ""
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if pattern.startswith("**/", index):
            out += "(?:.*/)?"
            index += 3
        elif pattern.startswith("**", index):
            out += ".*"
            index += 2
        elif char == "*":
            out += "[^/]*"
            index += 1
        elif char == "?":
            out += "[^/]"
            index += 1
        else:
            out += re.escape(char)
            index += 1
    prefix = "" if anchored else "(?:.*/)?"
    return re.compile(f"^{prefix}{out}$")


def match_paths(path: str, patterns: list[str]) -> tuple[bool, bool]:
    """返回 (是否选中, 是否命中过包含规则)。排除优先于包含。"""
    included = any(glob_to_regex(p).match(path) for p in patterns if not p.startswith("!"))
    excluded = any(glob_to_regex(p[1:]).match(path) for p in patterns if p.startswith("!"))
    return included and not excluded, included


@dataclass
class Check:
    name: str
    command: str
    kind: str = "unit"
    paths: list[str] | None = None
    timeout: int = DEFAULT_TIMEOUT
    needs_base: bool = False
    skip_if_failed: bool = False
    desc: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Check":
        return cls(
            name=data["name"],
            command=data["command"],
            kind=data.get("kind", "unit"),
            paths=data.get("paths"),
            timeout=int(data.get("timeout", DEFAULT_TIMEOUT)),
            needs_base=bool(data.get("needs_base", False)),
            skip_if_failed=bool(data.get("skip_if_failed", False)),
            desc=data.get("desc", ""),
        )


@dataclass
class Result:
    name: str
    kind: str
    status: str
    seconds: float = 0.0
    reason: str = ""
    command: str = ""
    tail: list[str] = field(default_factory=list)
    exit_code: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data = {
            "name": self.name, "kind": self.kind, "status": self.status,
            "seconds": round(self.seconds, 2), "reason": self.reason, "command": self.command,
        }
        if self.exit_code is not None:
            data["exit_code"] = self.exit_code
        if self.tail:
            data["tail"] = self.tail
        return data


def load_config(root: Path, path: str | None = None) -> tuple[dict[str, Any], list[Diagnostic]]:
    config_path = Path(path) if path else root / ".wskill" / "gate.json"
    diags: list[Diagnostic] = []
    if not config_path.is_file():
        diags.append(Diagnostic(str(config_path), "GATE_CONFIG_MISSING",
                                "没有门禁配置；用 wskill init 生成，或手写 .wskill/gate.json"))
        return {}, diags
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except ValueError as error:
        diags.append(Diagnostic(str(config_path), "GATE_CONFIG_INVALID", f"JSON 解析失败：{error}"))
        return {}, diags
    names: set[str] = set()
    for index, item in enumerate(config.get("checks", [])):
        where = f"{config_path.name}#checks[{index}]"
        if not isinstance(item, dict) or not item.get("name") or not item.get("command"):
            diags.append(Diagnostic(where, "CHECK_INVALID", "每个检查都要有 name 和 command"))
            continue
        if item["name"] in names:
            diags.append(Diagnostic(where, "CHECK_DUPLICATE", f"检查重名：{item['name']}"))
        names.add(item["name"])
        if item.get("kind", "unit") not in KINDS:
            diags.append(Diagnostic(where, "CHECK_KIND_INVALID", f"kind 只能是 {' / '.join(KINDS)}"))
        if "paths" in item and not (isinstance(item["paths"], list) and item["paths"]):
            diags.append(Diagnostic(where, "CHECK_PATHS_INVALID", "paths 要么不写，要么写成非空列表"))
    for index, item in enumerate(config.get("unchecked", [])):
        if not item.get("why"):
            diags.append(Diagnostic(f"{config_path.name}#unchecked[{index}]", "UNCHECKED_WHY_MISSING",
                                    "登记不需要检查的路径时必须写 why"))
    return config, diags


def resolve_base(root: Path, base: str | None) -> tuple[str | None, str]:
    """返回 (可用的 base ref, 说明)。没有给 base 时依次试上游分支和 origin/HEAD。"""
    try:
        run_git(root, ["rev-parse", "--git-dir"])
    except RuntimeError:
        return None, "不在 Git 仓库里"
    candidates = [base] if base else ["@{upstream}", "origin/HEAD"]
    for candidate in candidates:
        try:
            run_git(root, ["rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}"])
            return candidate, f"base={candidate}"
        except RuntimeError:
            continue
    if base:
        return None, f"ref 不存在：{base}"
    return None, "没有上游分支，也没有 origin/HEAD"


def changed_files(root: Path, base: str | None) -> list[str]:
    files: set[str] = set()
    if base:
        files.update(run_git(root, ["diff", "--name-only", f"{base}...HEAD"]).splitlines())
    files.update(run_git(root, ["diff", "--name-only", "HEAD"], check=False).splitlines())
    files.update(run_git(root, ["ls-files", "--others", "--exclude-standard"]).splitlines())
    return sorted(item for item in files if item)


def select(checks: list[Check], unchecked: list[dict[str, Any]], files: list[str] | None,
           force_all: bool, base: str | None) -> tuple[dict[str, str], list[str]]:
    """返回 ({检查名: 不跑的原因或空串}, 没判过的文件)。"""
    decisions: dict[str, str] = {}
    unjudged: list[str] = []
    run_all = force_all or files is None
    if files is not None and not force_all:
        unchecked_patterns = [p for item in unchecked for p in item.get("paths", [])]
        for path in files:
            judged = any(match_paths(path, check.paths)[1] for check in checks if check.paths)
            judged = judged or match_paths(path, unchecked_patterns)[0]
            if not judged:
                unjudged.append(path)
        if unjudged:
            run_all = True
    for check in checks:
        if check.needs_base and not base:
            decisions[check.name] = "跳过：没有可比较的 base"
        elif run_all or not check.paths:
            decisions[check.name] = ""
        elif any(match_paths(path, check.paths)[0] for path in files or []):
            decisions[check.name] = ""
        else:
            decisions[check.name] = "跳过：本次改动没碰到它的触发路径"
    return decisions, unjudged


def run_check(check: Check, root: Path, base: str | None) -> Result:
    command = check.command.replace("{base}", shlex.quote(base or ""))
    env = dict(os.environ, WSKILL_BASE=base or "")
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command, shell=True, cwd=root, env=env, capture_output=True, text=True, timeout=check.timeout
        )
    except subprocess.TimeoutExpired:
        return Result(check.name, check.kind, "failed", time.monotonic() - started,
                      f"超时（{check.timeout}s）", command)
    seconds = time.monotonic() - started
    output = (completed.stdout + completed.stderr).splitlines()
    if completed.returncode == 0:
        return Result(check.name, check.kind, "passed", seconds, "", command, exit_code=0)
    return Result(check.name, check.kind, "failed", seconds, f"退出码 {completed.returncode}",
                  command, output[-TAIL_LINES:], completed.returncode)


RECORD_PATH = ".wskill/last-gate.local.json"
SNAPSHOT_EXCLUDE = (RECORD_PATH, "deliveries")  # 门禁记录与交付笔记不算代码改动


def worktree_snapshot(root: Path) -> dict[str, Any] | None:
    """当前工作区内容的快照：用临时索引把工作区（含未跟踪文件）写成一棵 Git 树，取树哈希。不是 Git 仓库时返回 None。

    用来回答「门禁验证的是不是现在这份代码」：改文件、新增或删除文件都会改变树哈希；
    把验证过的内容原样提交，树哈希不变，证据仍然有效。被 .gitignore 忽略的文件不参与；
    门禁记录和 deliveries/ 下的交付笔记无论是否被忽略都不参与。不改动真实的暂存区。
    """
    import tempfile

    try:
        run_git(root, ["rev-parse", "--is-inside-work-tree"])
    except RuntimeError:
        return None
    head = run_git(root, ["rev-parse", "--verify", "-q", "HEAD"], check=False).strip() or None
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": os.path.join(tmp, "index")}
        steps = ([["read-tree", "HEAD"]] if head else []) + [
            ["add", "-A", "--", "."],  # 被 .gitignore 忽略的文件 git 自己会跳过；排除项由下一步统一剔除
            ["rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", *SNAPSHOT_EXCLUDE],  # HEAD 里已提交的也剔除
            ["write-tree"],
        ]
        out = ""
        for args in steps:
            done = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, check=False)
            if done.returncode != 0:
                return {"head": head, "fingerprint": None, "error": done.stderr.strip()[:200]}
            out = done.stdout
    return {"head": head, "fingerprint": out.strip()}


def record(root: Path, report: dict[str, Any], record_path: Path | None = None) -> dict[str, Any] | None:
    """把一次真实执行（非 dry-run）的门禁结论和它验证的快照写到本地记录。

    ``record_path`` 默认是仓库内的 ``.wskill/last-gate.local.json``；别人的仓库里由 ``records.locate`` 给出仓库外的路径。
    """
    snapshot = worktree_snapshot(root)
    if snapshot is None or report.get("verdict") not in ("passed", "failed"):
        return None
    from datetime import datetime, timezone

    entry = {"verdict": report["verdict"], "scope": report.get("scope"), **snapshot,
             "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "repo": str(root)}
    path = record_path or root / RECORD_PATH
    ensure_dir(path.parent)
    path.write_text(json.dumps(entry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return entry


def freshness(root: Path, record_path: Path | None = None) -> dict[str, Any]:
    """门禁证据是否覆盖当前代码：none（没跑过）/ failed / stale（之后又改过）/ fresh。"""
    path = record_path or root / RECORD_PATH
    if not path.is_file():
        return {"state": "none", "reason": "还没有门禁记录：先跑 wskill gate"}
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "none", "reason": f"门禁记录读不了：{RECORD_PATH}"}
    if not entry.get("fingerprint"):
        return {"state": "none", "record": entry, "reason": "门禁记录里没有可用的快照指纹：重跑 wskill gate"}
    current = worktree_snapshot(root)
    if entry.get("verdict") != "passed":
        return {"state": "failed", "record": entry, "reason": "最近一次门禁没通过"}
    if current is None or not current.get("fingerprint"):
        return {"state": "none", "record": entry, "reason": f"算不出当前快照：{(current or {}).get('error', '不是 Git 仓库')}"}
    if current.get("fingerprint") != entry.get("fingerprint"):
        return {"state": "stale", "record": entry, "current": current,
                "reason": "门禁验证之后代码内容又改过（修改、新增或删除了文件）：重跑 wskill gate"}
    return {"state": "fresh", "record": entry}


def run(root: Path, base: str | None = None, force_all: bool = False, only: list[str] | None = None,
        dry_run: bool = False, config_path: str | None = None, quick: bool = False) -> dict[str, Any]:
    config, diags = load_config(root, config_path)
    checks = [Check.from_dict(item) for item in config.get("checks", [])
              if isinstance(item, dict) and item.get("name") and item.get("command")]
    if only:
        unknown = sorted(set(only) - {check.name for check in checks})
        for name in unknown:
            diags.append(Diagnostic("gate", "CHECK_UNKNOWN", f"没有叫 {name} 的检查"))
        checks = [check for check in checks if check.name in only]

    if quick:
        # 提交前的轻量门禁：只跑 static / metric，单测与 E2E 留给完整门禁或推送前
        checks = [check for check in checks if check.kind not in ("unit", "e2e")]
    resolved, base_note = resolve_base(root, base)
    files: list[str] | None
    try:
        files = changed_files(root, resolved) if resolved else None
    except RuntimeError as error:
        files, base_note = None, f"取改动失败：{error}"
    decisions, unjudged = select(checks, config.get("unchecked", []), files, force_all, resolved)

    if force_all:
        scope = "全跑：--all"
    elif quick:
        scope = "轻量：--quick（只跑 static / metric，单测与 E2E 不在此列）" + f"，{base_note}"
    elif files is None:
        scope = f"全跑：{base_note}"
    elif unjudged:
        scope = f"全跑：{len(unjudged)} 个改动文件没被任何检查或 unchecked 认领"
    else:
        scope = f"按路径选：{base_note}，改动 {len(files)} 个文件"

    results: list[Result] = []
    failed = False
    for check in checks:
        reason = decisions[check.name]
        if not reason and check.skip_if_failed and failed:
            reason = "跳过：前面已有检查失败"
        if reason:
            results.append(Result(check.name, check.kind, "skipped", reason=reason))
            continue
        if dry_run:
            results.append(Result(check.name, check.kind, "planned",
                                  command=check.command.replace("{base}", base or resolved or "")))
            continue
        result = run_check(check, root, resolved)
        failed = failed or result.status == "failed"
        results.append(result)

    has_config_error = any(item.level == "error" for item in diags)
    verdict = "planned" if dry_run else ("failed" if failed or has_config_error else "passed")
    return {
        "quick": quick,
        "ok": verdict in ("passed", "planned"),
        "command": "gate",
        "verdict": verdict,
        "base": resolved,
        "scope": scope,
        "changed_files": files,
        "unjudged": unjudged[:MAX_UNJUDGED],
        "unjudged_total": len(unjudged),
        "results": [result.to_dict() for result in results],
        "diagnostics": [item.to_dict() for item in diags],
    }


def render(report: dict[str, Any]) -> list[str]:
    status_mark = {"passed": "通过", "failed": "失败", "skipped": "跳过", "planned": "计划"}
    lines = [f"门禁范围：{report['scope']}"]
    if report["unjudged"]:
        more = report["unjudged_total"] - len(report["unjudged"])
        lines.append("  没判过的文件：" + "、".join(report["unjudged"]) + (f" 等 {more} 个" if more > 0 else ""))
    for item in report["diagnostics"]:
        lines.append(f"  [{item['level']}] {item['path']} {item['code']}: {item['message']}")
    for item in report["results"]:
        seconds = f" {item['seconds']}s" if item["status"] in ("passed", "failed") else ""
        extra = f" — {item['reason']}" if item["reason"] else ""
        lines.append(f"- [{status_mark.get(item['status'], item['status'])}] {item['name']}（{item['kind']}）{seconds}{extra}")
        if item["status"] == "planned":
            lines.append(f"    $ {item['command']}")
        if item["status"] == "failed":
            for tail in item.get("tail", [])[-10:]:
                lines.append(f"    | {tail}")
            lines.append(f"    本机重跑：{item['command']}")
    verdict = {"passed": "通过", "failed": "没通过", "planned": "仅计划，未执行"}[report["verdict"]]
    failed = sum(1 for item in report["results"] if item["status"] == "failed")
    lines.append(f"结论：{verdict}" + (f"（{failed} 项失败）" if failed else ""))
    return lines
