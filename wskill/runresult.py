"""版本化运行结果：校验 Node/loom 产物，并生成可移植的交付摘要。

schemaVersion=1 只描述一次本地运行的**执行与验证事实**，不描述业务是否上线：
``runId`` 标识运行，``resultHash`` 由 wskill 对完整 JSON 计算，不依赖 Git commit。
校验通过只表示结果内部一致、证据定位非空，不判断证据语义或任务价值。
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from wskill.common import Diagnostic

SCHEMA_VERSION = 1
STATUSES = ("success", "failed", "partial")
VERIFICATION_STATUSES = ("verified", "failed", "skipped", "unknown")
TOP_FIELDS = ("schemaVersion", "runId", "task", "status", "commands", "tests",
              "artifacts", "verification", "limitations")
TEST_FIELDS = ("collected", "passed", "skipped", "failed")


def _error(path: str, code: str, message: str) -> Diagnostic:
    return Diagnostic(path, code, message)


def _object(value: Any, path: str, allowed: tuple[str, ...], required: tuple[str, ...],
            diags: list[Diagnostic]) -> dict[str, Any]:
    if not isinstance(value, dict):
        diags.append(_error(path, "RUN_RESULT_FIELD_INVALID", "必须是 JSON 对象"))
        return {}
    for key in required:
        if key not in value:
            diags.append(_error(path, "RUN_RESULT_FIELD_MISSING", f"缺少字段 {key}"))
    for key in value:
        if key not in allowed:
            diags.append(_error(f"{path}.{key}", "RUN_RESULT_UNKNOWN_FIELD", "契约没有声明这个字段"))
    return value


def _string(value: Any, path: str, diags: list[Diagnostic], allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        diags.append(_error(path, "RUN_RESULT_FIELD_INVALID", "必须是非空字符串" if not allow_empty else "必须是字符串"))
        return ""
    return value


def _integer(value: Any, path: str, diags: list[Diagnostic]) -> int | None:
    if type(value) is not int or value < 0:
        diags.append(_error(path, "RUN_RESULT_FIELD_INVALID", "必须是非负整数"))
        return None
    return value


def validate_result(data: Any, where: str = "run-result.json") -> list[Diagnostic]:
    """返回错误列表；空列表表示契约与内部一致性都通过。"""
    diags: list[Diagnostic] = []
    if not isinstance(data, dict):
        return [_error(where, "RUN_RESULT_FIELD_INVALID", "运行结果必须是 JSON 对象")]
    for key in TOP_FIELDS:
        if key not in data:
            diags.append(_error(where, "RUN_RESULT_FIELD_MISSING", f"缺少字段 {key}"))
    for key in data:
        if key not in TOP_FIELDS:
            diags.append(_error(f"{where}.{key}", "RUN_RESULT_UNKNOWN_FIELD", "契约没有声明这个字段"))

    version = data.get("schemaVersion")
    if type(version) is not int or version != SCHEMA_VERSION:
        diags.append(_error(f"{where}.schemaVersion", "RUN_RESULT_SCHEMA_UNSUPPORTED",
                            f"只支持 schemaVersion={SCHEMA_VERSION}，收到 {version!r}"))
    _string(data.get("runId"), f"{where}.runId", diags)
    task = _object(data.get("task"), f"{where}.task", ("id", "title"), ("id", "title"), diags)
    _string(task.get("id"), f"{where}.task.id", diags)
    _string(task.get("title"), f"{where}.task.title", diags)
    status = data.get("status")
    if status not in STATUSES:
        diags.append(_error(f"{where}.status", "RUN_RESULT_FIELD_INVALID",
                            f"status 只能是 {' / '.join(STATUSES)}"))

    commands = data.get("commands")
    command_failures: list[str] = []
    if not isinstance(commands, list) or not commands:
        diags.append(_error(f"{where}.commands", "RUN_RESULT_FIELD_INVALID", "至少记录一条实际执行命令"))
        commands = []
    for index, item in enumerate(commands):
        path = f"{where}.commands[{index}]"
        command = _object(item, path, ("command", "exitCode"), ("command", "exitCode"), diags)
        command_text = _string(command.get("command"), f"{path}.command", diags)
        exit_code = command.get("exitCode")
        if type(exit_code) is not int:
            diags.append(_error(f"{path}.exitCode", "RUN_RESULT_FIELD_INVALID", "exitCode 必须是整数"))
        elif exit_code != 0:
            command_failures.append(command_text or path)

    tests = _object(data.get("tests"), f"{where}.tests", TEST_FIELDS, TEST_FIELDS, diags)
    counts = {key: _integer(tests.get(key), f"{where}.tests.{key}", diags) for key in TEST_FIELDS}
    if all(value is not None for value in counts.values()):
        expected = counts["passed"] + counts["skipped"] + counts["failed"]
        if counts["collected"] != expected:
            diags.append(_error(f"{where}.tests", "RUN_RESULT_TEST_COUNTS",
                                "collected 必须等于 passed + skipped + failed；skipped 不能计入 passed"))

    artifacts = data.get("artifacts")
    if not isinstance(artifacts, list):
        diags.append(_error(f"{where}.artifacts", "RUN_RESULT_FIELD_INVALID", "artifacts 必须是数组"))
        artifacts = []
    for index, item in enumerate(artifacts):
        path = f"{where}.artifacts[{index}]"
        artifact = _object(item, path, ("path", "note"), ("path",), diags)
        _string(artifact.get("path"), f"{path}.path", diags)
        if "note" in artifact:
            _string(artifact["note"], f"{path}.note", diags, allow_empty=True)

    verification = _object(data.get("verification"), f"{where}.verification",
                           ("status", "evidence"), ("status", "evidence"), diags)
    verification_status = verification.get("status")
    if verification_status not in VERIFICATION_STATUSES:
        diags.append(_error(f"{where}.verification.status", "RUN_RESULT_FIELD_INVALID",
                            f"verification.status 只能是 {' / '.join(VERIFICATION_STATUSES)}"))
    evidence = verification.get("evidence")
    if not isinstance(evidence, list):
        diags.append(_error(f"{where}.verification.evidence", "RUN_RESULT_FIELD_INVALID", "evidence 必须是数组"))
        evidence = []
    for index, item in enumerate(evidence):
        path = f"{where}.verification.evidence[{index}]"
        entry = _object(item, path, ("locator", "note"), ("locator",), diags)
        _string(entry.get("locator"), f"{path}.locator", diags)
        if "note" in entry:
            _string(entry["note"], f"{path}.note", diags, allow_empty=True)

    limitations = data.get("limitations")
    if not isinstance(limitations, list):
        diags.append(_error(f"{where}.limitations", "RUN_RESULT_FIELD_INVALID",
                            "limitations 必须是数组；没有限制也要显式写空数组"))
        limitations = []
    for index, item in enumerate(limitations):
        _string(item, f"{where}.limitations[{index}]", diags)

    if status == "success" and command_failures:
        diags.append(_error(f"{where}.status", "RUN_RESULT_STATUS_INCONSISTENT",
                            "有命令退出码非 0，不能声明 success：" + "、".join(command_failures)))
    if status == "success" and counts.get("failed"):
        diags.append(_error(f"{where}.status", "RUN_RESULT_STATUS_INCONSISTENT",
                            "tests.failed 非 0，不能声明 success"))
    if status == "success" and verification_status == "failed":
        diags.append(_error(f"{where}.status", "RUN_RESULT_STATUS_INCONSISTENT",
                            "verification.status=failed，不能声明 success"))
    if verification_status == "verified":
        if not evidence:
            diags.append(_error(f"{where}.verification.evidence", "RUN_RESULT_EVIDENCE_EMPTY",
                                "声明 verified 时至少要有一条 evidence locator"))
        if command_failures or counts.get("failed"):
            diags.append(_error(f"{where}.verification.status", "RUN_RESULT_VERIFICATION_INCONSISTENT",
                                "命令失败或 tests.failed 非 0 时，不能声明 verified"))
    return diags


def result_hash(data: dict[str, Any]) -> str:
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_summary(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "task": data["task"],
        "runId": data["runId"],
        "status": data["status"],
        "resultHash": result_hash(data),
        "commands": data["commands"],
        "tests": data["tests"],
        "artifacts": data["artifacts"],
        "verification": data["verification"],
        "limitations": data["limitations"],
    }


def render_markdown(data: dict[str, Any]) -> str:
    summary = build_summary(data)
    task = summary["task"]
    tests = summary["tests"]
    verification = summary["verification"]
    failed_commands = [item for item in summary["commands"] if item["exitCode"] != 0]
    lines = [
        "# 任务交付摘要", "",
        f"- 任务：{task['title']}（{task['id']}）",
        f"- 运行 ID：{summary['runId']}",
        f"- 结果 hash：{summary['resultHash']}",
        f"- 运行状态：{summary['status']}", "",
        "## 已实现", "",
        f"- 生产方任务声明：{task['title']}",
        f"- 实际记录命令 {len(summary['commands'])} 条；失败 {len(failed_commands)} 条。", "",
        "## 已验证", "",
        f"- 核验状态：{verification['status']}",
        f"- 测试：collected {tests['collected']} / passed {tests['passed']} / "
        f"skipped {tests['skipped']} / failed {tests['failed']}",
    ]
    for item in summary["commands"]:
        lines.append(f"- `{item['command']}` → exit {item['exitCode']}")
    if not tests["collected"]:
        lines.append("- 没有可报告的测试计数；命令成功不代表测试通过。")
    if verification["evidence"]:
        for item in verification["evidence"]:
            note = f"：{item['note']}" if item.get("note") else ""
            lines.append(f"- 证据定位：{item['locator']}{note}")
    else:
        lines.append("- 证据定位：无")
    lines.extend(["", "## 跳过", ""])
    lines.append(f"- 测试 skipped {tests['skipped']} 条；未计入 passed。" if tests["skipped"] else "- 无跳过测试。")
    lines.extend(["", "## 未知与人工限制", ""])
    lines.extend(f"- {item}" for item in summary["limitations"])
    if not summary["limitations"]:
        lines.append("- 生产方未声明额外限制。")
    lines.extend(["", "> 摘要只校验运行结果的契约和内部一致性，不证明证据语义或业务效果。", ""])
    return "\n".join(lines)
