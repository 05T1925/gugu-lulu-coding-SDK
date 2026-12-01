"""交付的阶段状态机与决策账本。

**阶段状态机**：一份交付可以绑定一条工作流（``spec/workflows.json``，如 feature、bugfix）。
每个阶段对应 ``deliveries/<名字>/stages/<序号>-<阶段>.md``，模板里列出这个阶段要写清的事实。

- ``wskill flow start <名字> --workflow bugfix``：绑定工作流，生成第一个阶段文件
- ``wskill flow status <名字>``：当前阶段、已完成阶段、下一阶段
- ``wskill flow advance <名字>``：当前阶段文件填过（不再是模板原样）才推进，生成下一阶段文件
- 不许跳阶段、不许手改 state；阶段产物没写就不推进
- 工作流可声明 ``human_gates``：这些阶段推进时必须带 ``--approved-by <人>``，表示用户明确放行；
  Agent 不得自己替用户填。每次推进（含放行人）追加到 ``flow-history.jsonl``，只追加不改

**决策账本**：``deliveries/<名字>/decisions.jsonl``，一行一条，只追加不改不删。

- 纠正以前的判断：新写一条，``supersedes`` 指向旧 id，旧的永久保留
- ``reason`` 只写可辩护的理由（证据、规则、阈值、人工覆盖），不写推理过程
- 动作执行前先落盘，动作失败也不丢决策
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from wskill.common import ensure_dir
from wskill.delivery import DeliveryError, _write, load, manifest_path

DECISION_TYPES = ("design", "review", "test-judgment", "root-cause", "scope", "authorize", "risk-accept", "other")
DECISION_ACTIONS = ("accept", "reject", "rollback", "skip", "pass", "block", "fix", "defer", "escalate")
PLACEHOLDER = "（待填写）"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_workflows(root: Path) -> dict[str, Any]:
    for candidate in (root / "spec" / "workflows.json", Path(__file__).resolve().parent.parent / "spec" / "workflows.json"):
        if candidate.is_file():
            return json.loads(candidate.read_text(encoding="utf-8"))["workflows"]
    raise DeliveryError("WORKFLOWS_MISSING", "找不到 spec/workflows.json")


def _stage_file(root: Path, name: str, index: int, stage: str) -> Path:
    return manifest_path(root, name).parent / "stages" / f"{index:02d}-{stage}.md"


def _template(workflow: str, stage: str, facts: str) -> str:
    items = [part.strip() for part in re.split(r"[、，,]", facts) if part.strip()]
    lines = [f"# {stage}（{workflow}）", "", "> 写完下面每一项再 `wskill flow advance`；写不了的写明原因。", ""]
    for item in items:
        lines += [f"## {item}", "", PLACEHOLDER, ""]
    return "\n".join(lines)


def start(root: Path, name: str, workflow: str) -> dict[str, Any]:
    workflows = load_workflows(root)
    if workflow not in workflows:
        raise DeliveryError("WORKFLOW_UNKNOWN", f"没有工作流 {workflow}；可选：{', '.join(workflows)}")
    manifest = load(root, name)
    state_path = manifest_path(root, name).parent / "flow.json"
    if state_path.exists():
        raise DeliveryError("FLOW_EXISTS", f"{name} 已绑定工作流；用 wskill flow status 查看")
    stages = list(workflows[workflow]["stages"])
    state = {"workflow": workflow, "stages": stages, "current": stages[0], "completed": [], "started_at": _now()}
    first = _stage_file(root, name, 1, stages[0])
    ensure_dir(first.parent)
    first.write_text(_template(workflow, stages[0], workflows[workflow]["stages"][stages[0]]), encoding="utf-8")
    _write(state_path, state)
    return {"state": state, "file": str(first), "title": manifest.get("title")}


def _state(root: Path, name: str) -> tuple[dict[str, Any], Path]:
    load(root, name)
    path = manifest_path(root, name).parent / "flow.json"
    if not path.is_file():
        raise DeliveryError("FLOW_MISSING", f"{name} 还没绑定工作流；先 wskill flow start {name} --workflow <名>")
    return json.loads(path.read_text(encoding="utf-8")), path


def status(root: Path, name: str) -> dict[str, Any]:
    state, _ = _state(root, name)
    if state["current"] is None:
        return {**state, "next": None, "file": None, "filled": True}
    index = state["stages"].index(state["current"])
    current_file = _stage_file(root, name, index + 1, state["current"])
    nxt = state["stages"][index + 1] if index + 1 < len(state["stages"]) else None
    return {**state, "next": nxt, "file": str(current_file), "filled": _filled(current_file)}


def _filled(path: Path) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    sections = re.split(r"^## ", text, flags=re.M)[1:]
    return bool(sections) and all(PLACEHOLDER not in section for section in sections)


def human_gates(root: Path, workflow: str) -> list[str]:
    return list(load_workflows(root).get(workflow, {}).get("human_gates") or [])


def _append_history(root: Path, name: str, record: dict[str, Any]) -> None:
    path = manifest_path(root, name).parent / "flow-history.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def history(root: Path, name: str) -> list[dict[str, Any]]:
    path = manifest_path(root, name).parent / "flow-history.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def advance(root: Path, name: str, approved_by: str | None = None) -> dict[str, Any]:
    state, path = _state(root, name)
    current = state["current"]
    if current is None:
        raise DeliveryError("FLOW_DONE", "所有阶段已完成")
    index = state["stages"].index(current)
    current_file = _stage_file(root, name, index + 1, current)
    if not _filled(current_file):
        raise DeliveryError("STAGE_UNFILLED", f"{current} 阶段还有「{PLACEHOLDER}」没写：{current_file}；"
                                             "写完（或写明为什么不适用）再推进")
    approver = (approved_by or "").strip()
    gated = current in human_gates(root, state["workflow"])
    if gated and not approver:
        raise DeliveryError("HUMAN_GATE", f"{current} 是人工门禁：把阶段文件给用户看，用户明确同意后用 "
                                          f"--approved-by <用户> 推进；不能由 Agent 自己放行")
    state["completed"].append(current)
    _append_history(root, name, {"at": _now(), "stage": current, "gate": gated,
                                 "approved_by": approver or None})
    workflows = load_workflows(root)
    if index + 1 < len(state["stages"]):
        nxt = state["stages"][index + 1]
        state["current"] = nxt
        nxt_file = _stage_file(root, name, index + 2, nxt)
        if not nxt_file.exists():
            nxt_file.write_text(_template(state["workflow"], nxt, workflows[state["workflow"]]["stages"][nxt]),
                                encoding="utf-8")
        _write(path, state)
        return {"state": state, "file": str(nxt_file)}
    state["current"] = None
    state["finished_at"] = _now()
    _write(path, state)
    return {"state": state, "file": None}


# ---------------------------------------------------------------- 决策账本

def _ledger(root: Path, name: str) -> Path:
    load(root, name)
    return manifest_path(root, name).parent / "decisions.jsonl"


def decisions(root: Path, name: str) -> list[dict[str, Any]]:
    path = _ledger(root, name)
    if not path.is_file():
        return []
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            items.append(json.loads(line))
    superseded = {item.get("supersedes") for item in items if item.get("supersedes")}
    for item in items:
        item["active"] = item["id"] not in superseded
    return items


def decide(root: Path, name: str, data: dict[str, Any]) -> dict[str, Any]:
    missing = [key for key in ("type", "subject", "action", "reason") if not str(data.get(key, "")).strip()]
    if missing:
        raise DeliveryError("DECISION_INVALID", f"缺字段：{', '.join(missing)}")
    if data["type"] not in DECISION_TYPES:
        raise DeliveryError("DECISION_INVALID", f"type 只能是 {' / '.join(DECISION_TYPES)}")
    if data["action"] not in DECISION_ACTIONS:
        raise DeliveryError("DECISION_INVALID", f"action 只能是 {' / '.join(DECISION_ACTIONS)}")
    evidence = data.get("evidence", [])
    if not isinstance(evidence, list):
        raise DeliveryError("DECISION_INVALID", "evidence 要是列表：[{source, fact}]")
    existing = decisions(root, name)
    supersedes = data.get("supersedes")
    if supersedes and supersedes not in {item["id"] for item in existing}:
        raise DeliveryError("DECISION_INVALID", f"supersedes 指向的决策不存在：{supersedes}")
    record = {
        "id": f"dec-{len(existing) + 1:03d}",
        "type": data["type"], "subject": data["subject"], "action": data["action"],
        "reason": data["reason"], "evidence": evidence,
        "snapshot": data.get("snapshot"), "approval": data.get("approval"),
        "supersedes": supersedes, "created_at": _now(),
    }
    with open(_ledger(root, name), "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
