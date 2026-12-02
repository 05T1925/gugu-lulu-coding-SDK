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
from datetime import date
from pathlib import Path

from wskill.common import ensure_dir
from wskill.materials import LESSON_KINDS

ID_RE = re.compile(r"^L(\d{4,})")
TRACE_RE = re.compile(r"原 L(\d{4,})")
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
