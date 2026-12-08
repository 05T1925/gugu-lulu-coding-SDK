"""经验笔记：把实习和项目里学到的东西沉淀成可搜、可引用的小卡片。

每条一个文件 ``notes/lessons/<id>-<slug>.md``，id 形如 ``L0001``，编号只增不复用：
合并删除的卡片在目标里留「由原 Lxxxx 并入」，这些号也不再分配。
frontmatter 必填 ``id``、``title``、``date``、``kind``，建议填 ``tags``、``source``。

``kind`` 只有五种：
- pattern：值得复用的做法
- pitfall：踩过的坑（现象 → 根因 → 怎么避免）
- rule：已经验证、以后要遵守的硬规则
- tool：工具或命令的用法
- decision：一次技术选型或取舍，及其理由

正文固定四节：背景、要点、证据、怎么用。证据写可复核的出处（提交、文档、命令输出摘要），
不写私有名字、真实路径、凭证；不确定的标【待验证】。
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from wskill.common import ensure_dir, run_git
from wskill.materials import LESSON_KINDS

ID_RE = re.compile(r"^L(\d{4,})")
TRACE_RE = re.compile(r"原 L(\d{4,})")
CARD_FILE_RE = re.compile(r"^(L\d{4,})-.*\.md$")
# 存量审计的硬约束：连续这么多轮删卡数没有递减，就必须停止存量审计
AUDIT_STOP_STREAK = 2
# 存量审计轮次台账：每轮一条，含 0 张的轮次；没有它，「上一轮」只能按删过卡的提交猜
LEDGER_NAME = "audit-rounds.json"
# 连续这么多轮「新增 0 且未做存量审计」就强制下一轮转方向：不再靠「同比是否递减」自证健康
DIRECTION_ZERO_STREAK = 3
SKIP_DIRS = {".git", "node_modules", ".venv", "dist"}

TEMPLATE = """---
id: {id}
title: {title}
date: "{date}"
kind: {kind}
tags: [{tags}]
source: {source}
---

## 背景

（在什么场景下遇到；脱敏，不写私有名字）

## 要点

- 

## 证据

- （可复核的出处；没验证过的写【待验证】）

## 怎么用

- 下次遇到 ___ 时，先 ___
"""


def _search_root(folder: Path) -> Path:
    for candidate in (folder, *folder.parents):
        if (candidate / ".git").exists() or (candidate / "packages").is_dir():
            return candidate
    return folder


def next_id(folder: Path) -> str:
    """下一个编号：现有卡片和「由原 Lxxxx 并入」溯源标记里出现过的最大号 + 1，被合并删除的号不复用。"""
    numbers = [int(match.group(1)) for path in folder.glob("L*.md") if (match := ID_RE.match(path.name))]
    root = _search_root(folder)
    for path in root.rglob("*.md"):
        if SKIP_DIRS.intersection(path.relative_to(root).parts):
            continue
        try:
            numbers.extend(int(n) for n in TRACE_RE.findall(path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError):
            continue
    return f"L{(max(numbers) + 1) if numbers else 1:04d}"


def slugify(title: str) -> str:
    ascii_part = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return ascii_part[:40].strip("-") or "note"


def create(folder: Path, title: str, kind: str, tags: list[str], source: str = "", slug: str | None = None) -> Path:
    if kind not in LESSON_KINDS:
        raise ValueError(f"kind 只能是 {' / '.join(LESSON_KINDS)}")
    ensure_dir(folder)
    lesson_id = next_id(folder)
    path = folder / f"{lesson_id}-{slug or slugify(title)}.md"
    content = TEMPLATE.format(
        id=lesson_id,
        title=title.replace("\n", " "),
        date=date.today().isoformat(),
        kind=kind,
        tags=", ".join(tags),
        source=source or "实践总结",
    )
    path.write_text(content, encoding="utf-8")
    return path


# ---------------------------------------------------------------- 存量审计：删卡数要递减

@dataclass
class ChurnRound:
    """一个改动了经验卡目录的提交（或未提交的改动）里，删掉、新增、拆回了哪些卡。"""

    commit: str
    subject: str
    removed: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    restored: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"commit": self.commit, "subject": self.subject, "removed": self.removed,
                "added": self.added, "restored": self.restored}


def _card_ids(paths: list[str]) -> set[str]:
    ids = set()
    for path in paths:
        match = CARD_FILE_RE.match(Path(path).name)
        if match:
            ids.add(match.group(1))
    return ids


def _round(commit: str, subject: str, deleted: list[str], created: list[str], seen_removed: set[str]) -> ChurnRound:
    gone, new = _card_ids(deleted), _card_ids(created)
    renamed = gone & new  # 同号删了又建，是改文件名，不算删卡
    gone, new = gone - renamed, new - renamed
    restored = sorted(new & seen_removed)
    seen_removed.update(gone)
    seen_removed.difference_update(restored)
    return ChurnRound(commit, subject, sorted(gone), sorted(new - set(restored)), restored)


def churn(folder: Path, include_worktree: bool = False) -> list[ChurnRound]:
    """按提交时间顺序列出经验卡目录的增删。数从 Git 历史算，不信提交说明里自报的数。"""
    rounds: list[ChurnRound] = []
    seen_removed: set[str] = set()
    has_head = bool(run_git(folder, ["rev-parse", "--verify", "--quiet", "HEAD"], check=False).strip())
    if has_head:
        log = run_git(folder, ["log", "--reverse", "--no-renames", "--format=%x1e%h%x1f%s", "--name-status", "--", "."])
        for chunk in log.split("\x1e"):
            if not chunk.strip():
                continue
            header, _, rest = chunk.partition("\n")
            commit, _, subject = header.partition("\x1f")
            deleted, created = [], []
            for line in rest.splitlines():
                status, _, path = line.partition("\t")
                if status == "D":
                    deleted.append(path)
                elif status == "A":
                    created.append(path)
            rounds.append(_round(commit, subject, deleted, created, seen_removed))
    if include_worktree:
        deleted, created = [], []
        if has_head:
            for line in run_git(folder, ["diff", "HEAD", "--no-renames", "--name-status", "--", "."]).splitlines():
                status, _, path = line.partition("\t")
                if status == "D":
                    deleted.append(path)
                elif status == "A":
                    created.append(path)
        created += [p for p in run_git(folder, ["ls-files", "--others", "--exclude-standard", "--", "."]).splitlines() if p]
        rounds.append(_round("（未提交）", "工作区里还没提交的改动", deleted, created, seen_removed))
    return rounds


def audit_verdict(rounds: list[ChurnRound], streak: int = AUDIT_STOP_STREAK) -> dict:
    """存量审计的停止条件：只看删过卡的轮次；连续 ``streak`` 轮删卡数没有比上一轮少，就必须停止。

    没删卡的提交不进序列，不能用来打断「连续不递减」；最后一轮若是未提交的改动且没删卡，
    「本轮」记 0 张，但同样不打断序列。
    """
    rows = []
    previous = None
    for item in rounds:
        if not item.removed:
            continue
        count = len(item.removed)
        rows.append({**item.to_dict(), "count": count, "previous": previous,
                     "decreasing": None if previous is None else count < previous})
        previous = count
    tail = rows[-streak:] if streak > 0 else []
    stop = len(tail) == streak and all(row["decreasing"] is False for row in tail)
    last = rounds[-1] if rounds else None
    if last is not None and last.commit == "（未提交）" and not last.removed:
        current = {"commit": last.commit, "count": 0, "previous": previous,
                   "decreasing": None if previous is None else previous > 0}
    elif rows:
        current = {key: rows[-1][key] for key in ("commit", "count", "previous", "decreasing")}
    else:
        current = {"commit": None, "count": 0, "previous": None, "decreasing": None}
    return {"rounds": rows, "current": current, "stop": stop, "streak": streak,
            "restored": [r for item in rounds for r in item.restored]}


def verdict_line(current: dict) -> str:
    """审计记录里必须原样写的那一行。"""
    previous = current.get("previous")
    if previous is None:
        return f"本轮合并数量 {current['count']}，没有上一轮可比"
    answer = "是" if current.get("decreasing") else "否"
    if current["count"] == 0 and previous == 0:
        answer += "（两轮都是 0 张，没有在做存量审计）"
    return f"本轮合并数量 {current['count']}，相比上一轮（{previous} 张）是否递减：{answer}"



# ---------------------------------------------------------------- 审计轮次台账

def load_ledger(folder: Path) -> list[dict] | None:
    """读 ``notes/lessons/audit-rounds.json``；没有这个文件返回 None（退回按提交算轮次）。"""
    path = folder / LEDGER_NAME
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    rounds = data.get("rounds") if isinstance(data, dict) else None
    if not isinstance(rounds, list):
        raise ValueError(f"{LEDGER_NAME} 需要 {{\"rounds\": [...]}}")
    for item in rounds:
        if not (isinstance(item, dict) and isinstance(item.get("round"), int)
                and isinstance(item.get("removed"), list)
                and all(isinstance(card, str) and re.fullmatch(r"L\d{4,}", card) for card in item["removed"])):
            raise ValueError(f"{LEDGER_NAME} 每轮要有整数 round 和卡号列表 removed：{item!r}")
    numbers = [item["round"] for item in rounds]
    if numbers != sorted(set(numbers)):
        raise ValueError(f"{LEDGER_NAME} 的轮次号要递增且不重复：{numbers}")
    return rounds


def ledger_verdict(git_rounds: list[ChurnRound], ledger: list[dict], streak: int = AUDIT_STOP_STREAK) -> dict:
    """按台账算「本轮 / 上一轮」。删卡数仍以 Git 为准：台账里的卡号必须真的在历史里删过，
    Git 删了却没记进任何一轮的卡算作本轮（还没登记）。0 张的轮次照样占一轮。"""
    events = Counter(card for item in git_rounds for card in item.removed)
    recorded = Counter(card for item in ledger for card in item["removed"])
    unknown = sorted((recorded - events).elements())
    pending = sorted((events - recorded).elements())
    restored_git = [card for item in git_rounds for card in item.restored]
    restored_recorded = {card for item in ledger for card in item.get("restored", [])}
    pending_restored = [card for card in restored_git if card not in restored_recorded]
    rows, previous = [], None
    for item in ledger:
        count = len(item["removed"])
        rows.append({"round": item["round"], "count": count, "previous": previous,
                     "decreasing": None if previous is None else count < previous,
                     "restored": item.get("restored", []), "note": item.get("note", "")})
        previous = count
    next_round = (ledger[-1]["round"] + 1) if ledger else 1
    current = {"round": next_round, "commit": "（未登记）", "count": len(pending), "previous": previous,
               "decreasing": None if previous is None else len(pending) < previous,
               "removed": pending, "restored": pending_restored}
    sequence = rows + ([current] if pending else [])
    tail = sequence[-streak:] if streak > 0 else []
    # 0 张的轮次没有在做存量审计，「不递减」不计入停止条件（否则只要连着两轮不合并就永远报停）
    stop = len(tail) == streak and all(row["decreasing"] is False and row["count"] > 0 for row in tail)
    return {"rounds": rows, "current": current, "stop": stop, "streak": streak,
            "unknown": unknown, "restored": restored_git, "ledger": True}


def direction_shift(ledger: list[dict], streak: int = DIRECTION_ZERO_STREAK) -> dict:
    """显式的健康判定：连续 ``streak`` 轮新增 0 张且未删卡（没做存量审计），强制下一轮转方向。

    只数登记进台账的轮次；``added`` 缺失的轮次按未知处理，不算零新增（不拿缺数据凑结论）。
    """
    recent = ledger[-streak:]
    # 停滞 = 没新增卡、也没做存量整理、也没有工程 / 真实任务产出（kind=engineering）。
    # 只加文档或只搜集证据的轮次不算产出；kind 缺省按无产出处理，与引入该字段之前一致。
    trigger = len(recent) == streak and all(
        not item["removed"] and item.get("added") == 0 and item.get("kind") != "engineering"
        for item in recent)
    return {"trigger": trigger, "streak": streak,
            "rounds": [{"round": item["round"], "added": item.get("added"), "removed": len(item["removed"])}
                       for item in recent],
            "message": ("连续 %d 轮新增 0 张且未做存量审计：下一轮必须转方向（真实任务 / 工程化），"
                        "不要再安排证据搜集或存量整理" % streak) if trigger else "未触发转方向"}


def record_round(folder: Path, verdict: dict, note: str = "", added: int | None = None,
                 kind: str | None = None, evidence: str = "") -> tuple[dict, str]:
    """登记一轮。``kind=engineering`` 必须附 MR 号或 commit 凭据；没有凭据就按未知处理并返回一句提示。"""
    warning = ""
    if kind == "engineering" and not re.search(r"(!\d+\b|\b[0-9a-f]{7,40}\b)", evidence):
        kind, warning = None, "kind=engineering 需要 MR 号或 commit 凭据（--round-evidence），本轮按未知处理"
    """把本轮（未登记的删卡与拆回）写进台账，0 张也写。返回写入的那一条。"""
    path = folder / LEDGER_NAME
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"version": 1, "rounds": []}
    current = verdict["current"]
    entry = {"round": current["round"], "date": date.today().isoformat(), "removed": current["removed"],
             "restored": current["restored"],
             "added": (current.get("added", 0) if added is None else added)}
    if note:
        entry["note"] = note
    if kind:
        entry["kind"] = kind
    data.setdefault("rounds", []).append(entry)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return entry, warning
