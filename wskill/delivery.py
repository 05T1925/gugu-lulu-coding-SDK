"""轻量交付记录：一件成型的工作做了什么、在哪些仓库、哪些分支和 MR、交付了什么。

存在 ``<记录目录>/deliveries/<YYYY-MM-DD>-<slug>/manifest.json``（个人记录，需要时再挑着沉淀进 notes/）。
记录目录由 ``records.locate`` 决定：wskill 管理的项目里是仓库根（.gitignore 已忽略 deliveries/），
别人的仓库里默认写到仓库外，不进对方的 Git 树。

流程约定：
1. 开工先搜：``wskill delivery list --status in-progress <关键词>``，对得上就 update，没有才 create。
2. 事实出现就补：分支、MR、交付物、发现的问题，不攒到最后。
3. 收口要确认：实现、验证、MR 都到位后问一句「确认收口吗」，确认了才 close。
   ``kind=requirement`` 收口前必须至少有一个 MR 或交付物。
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from wskill.common import ensure_dir

SLUG_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*$")
KINDS = ("requirement", "bugfix", "research", "refactor", "ops", "learning")
STATUSES = ("in-progress", "closed")
LIST_FIELDS = ("repos", "mrs", "artifacts", "findings", "tags")
SCALAR_FIELDS = ("title", "kind", "summary", "status")


class DeliveryError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_name(slug: str, day: date | None = None) -> str:
    slug = slug.strip().lower()
    if SLUG_RE.match(slug):
        return slug
    if not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", slug):
        raise DeliveryError("BAD_SLUG", "slug 用小写字母、数字和单个连字符，比如 order-refund")
    return f"{(day or date.today()).isoformat()}-{slug}"


def base_dir(root: Path) -> Path:
    return root / "deliveries"


def manifest_path(root: Path, name: str) -> Path:
    return base_dir(root) / name / "manifest.json"


def validate(manifest: dict[str, Any]) -> list[str]:
    problems = []
    if not isinstance(manifest.get("title"), str) or not manifest["title"].strip():
        problems.append("title 必填")
    if manifest.get("kind") not in KINDS:
        problems.append(f"kind 只能是 {' / '.join(KINDS)}")
    if manifest.get("status") not in STATUSES:
        problems.append(f"status 只能是 {' / '.join(STATUSES)}")
    for key in LIST_FIELDS:
        if key in manifest and not isinstance(manifest[key], list):
            problems.append(f"{key} 必须是列表")
    unknown = set(manifest) - set(LIST_FIELDS) - set(SCALAR_FIELDS) - {"name", "created_at", "updated_at", "closed_at"}
    if unknown:
        problems.append("未知字段：" + "、".join(sorted(unknown)))
    return problems


def _write(path: Path, manifest: dict[str, Any]) -> None:
    ensure_dir(path.parent)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def create(root: Path, slug: str, data: dict[str, Any]) -> dict[str, Any]:
    name = make_name(slug)
    path = manifest_path(root, name)
    if path.exists():
        raise DeliveryError("EXISTS", f"{name} 已存在；同一件事请用 update")
    manifest = {"name": name, "status": "in-progress", "kind": "requirement", "created_at": _now()}
    manifest.update({key: value for key, value in data.items() if key not in ("name", "status", "created_at")})
    for key in LIST_FIELDS:
        manifest.setdefault(key, [])
    manifest["updated_at"] = manifest["created_at"]
    problems = validate(manifest)
    if problems:
        raise DeliveryError("INVALID_MANIFEST", "\n".join(f"- {item}" for item in problems))
    _write(path, manifest)
    return manifest


def load(root: Path, name: str) -> dict[str, Any]:
    path = manifest_path(root, name)
    if not path.is_file():
        raise DeliveryError("NOT_FOUND", f"没有 {name}；先 wskill delivery list 看看名字")
    return json.loads(path.read_text(encoding="utf-8"))


def update(root: Path, name: str, patch: dict[str, Any]) -> dict[str, Any]:
    """标量字段覆盖；列表字段追加并去重（按 JSON 内容判重）。"""
    manifest = load(root, name)
    if manifest.get("status") == "closed":
        raise DeliveryError("CLOSED", f"{name} 已收口；要继续就新建一份，或手动把 status 改回 in-progress")
    for key, value in patch.items():
        if key in LIST_FIELDS:
            values = value if isinstance(value, list) else [value]
            existing = manifest.setdefault(key, [])
            seen = {json.dumps(item, sort_keys=True, ensure_ascii=False) for item in existing}
            for item in values:
                marker = json.dumps(item, sort_keys=True, ensure_ascii=False)
                if marker not in seen:
                    existing.append(item)
                    seen.add(marker)
        elif key in ("name", "created_at", "updated_at", "closed_at", "status"):
            raise DeliveryError("BAD_INPUT", f"{key} 不能通过 update 修改")
        else:
            manifest[key] = value
    manifest["updated_at"] = _now()
    problems = validate(manifest)
    if problems:
        raise DeliveryError("INVALID_MANIFEST", "\n".join(f"- {item}" for item in problems))
    _write(manifest_path(root, name), manifest)
    return manifest


def close(root: Path, name: str, gate_root: Path | None = None, gate_record: Path | None = None) -> dict[str, Any]:
    """收口。``gate_root`` / ``gate_record``：交付记录写在仓库外时，门禁证据要按代码所在的仓库和对应的记录查。"""
    manifest = load(root, name)
    if manifest.get("status") == "closed":
        return manifest
    missing = []
    if manifest.get("kind") == "requirement" and not (manifest.get("mrs") or manifest.get("artifacts")):
        missing.append("requirement 至少要有一个 MR 或交付物")
    if not str(manifest.get("summary", "")).strip():
        missing.append("summary 为空：写一两句做成了什么、还剩什么")
    flow_path = manifest_path(root, name).parent / "flow.json"
    if flow_path.is_file():
        state = json.loads(flow_path.read_text(encoding="utf-8"))
        if state.get("current") is not None:
            missing.append(f"工作流还在 {state['current']} 阶段；走完 wskill flow advance 再收口")
    from wskill import gate  # 局部导入，避免循环依赖

    evidence = gate.freshness(gate_root or root, gate_record)
    if evidence["state"] in ("failed", "stale"):
        missing.append(f"门禁证据不覆盖当前代码（{evidence['state']}）：{evidence['reason']}")
    if missing:
        raise DeliveryError("INCOMPLETE", "\n".join(f"- {item}" for item in missing))
    if evidence["state"] == "none":
        manifest.setdefault("findings", []).append("收口时没有门禁记录：完成证据只来自人工说明")
    manifest["status"] = "closed"
    manifest["closed_at"] = _now()
    manifest["updated_at"] = manifest["closed_at"]
    _write(manifest_path(root, name), manifest)
    return manifest


def list_all(root: Path, status: str | None = None, words: list[str] | None = None) -> list[dict[str, Any]]:
    folder = base_dir(root)
    if not folder.is_dir():
        return []
    items = []
    lowered = [word.lower() for word in words or [] if word.strip()]
    for path in sorted(folder.glob("*/manifest.json"), reverse=True):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if status and manifest.get("status") != status:
            continue
        haystack = json.dumps(manifest, ensure_ascii=False).lower()
        if all(word in haystack for word in lowered):
            items.append(manifest)
    return items
