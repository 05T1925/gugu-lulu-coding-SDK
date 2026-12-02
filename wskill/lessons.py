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

import re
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
    return f"本轮合并数量 {current['count']}，相比上一轮（{previous} 张）是否递减：{answer}"
