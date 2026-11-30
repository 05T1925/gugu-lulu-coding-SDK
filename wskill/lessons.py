"""经验笔记：把实习和项目里学到的东西沉淀成可搜、可引用的小卡片。

每条一个文件 ``notes/lessons/<id>-<slug>.md``，id 形如 ``L0001``，连续编号不重置。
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


def next_id(folder: Path) -> str:
    numbers = [int(match.group(1)) for path in folder.glob("L*.md") if (match := ID_RE.match(path.name))]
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
