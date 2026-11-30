"""解析 Markdown 文件开头的 frontmatter。

只支持一个够用的 YAML 子集，换来零依赖和可预期的报错：

- 顶层 ``key: value``；key 由字母、数字、``_``、``.``、``-`` 组成
- 标量：字符串（可加单/双引号）、``true``/``false``、``null``/``~``、整数
- 行内列表：``[a, b, "c d"]``
- 块标量：``|``（保留换行）、``>``（折叠成一行），末尾空白会被去掉
- 缩进块：``- item`` 列表，或下一层 ``key: value`` 映射（可继续嵌套）
- 以 ``#`` 开头的整行注释

不支持锚点、多文档、列表里放映射等写法，遇到时报 FrontmatterError 并给出行号。
"""

from __future__ import annotations

import json
import re
from typing import Any

_KEY_RE = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)\s*:(?:[ \t]+(.*))?$")
_INT_RE = re.compile(r"^[-+]?\d+$")


class FrontmatterError(ValueError):
    """frontmatter 格式不对。``line`` 是在原文件中的行号（从 1 起），未知时为 None。"""

    def __init__(self, message: str, line: int | None = None):
        self.line = line
        super().__init__(f"第 {line} 行：{message}" if line else message)


def split(text: str) -> tuple[str | None, str, int]:
    """把文本拆成 (frontmatter 原文, 正文, 正文起始行号)。

    没有 frontmatter 时返回 (None, 原文, 1)。有开头 ``---`` 却没有收尾 ``---`` 时报错。
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text, 1
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            fm_text = "\n".join(lines[1:index])
            body = "\n".join(lines[index + 1:])
            return fm_text, body, index + 2
    raise FrontmatterError("frontmatter 以 --- 开头，但没有找到收尾的 ---", 1)


def parse(text: str) -> tuple[dict[str, Any], str]:
    """解析整份文本，返回 (元数据, 正文)。没有 frontmatter 时元数据为空字典。"""
    fm_text, body, _ = split(text)
    if fm_text is None:
        return {}, body
    return parse_block(fm_text.splitlines(), first_line=2), body


def parse_file(path) -> tuple[dict[str, Any], str]:
    with open(path, encoding="utf-8") as handle:
        return parse(handle.read())


def parse_block(lines: list[str], first_line: int = 1) -> dict[str, Any]:
    result: dict[str, Any] = {}
    index = 0
    while index < len(lines):
        raw = lines[index]
        lineno = first_line + index
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            index += 1
            continue
        if raw[0] in " \t":
            raise FrontmatterError("这一行缩进了，但上面没有可以挂靠的 key", lineno)
        match = _KEY_RE.match(raw.rstrip())
        if not match:
            raise FrontmatterError(f"看不懂这一行，应为 key: value 形式：{stripped[:40]}", lineno)
        key, value = match.group(1), (match.group(2) or "").strip()
        if key in result:
            raise FrontmatterError(f"key 重复：{key}", lineno)

        block: list[str] = []
        cursor = index + 1
        while cursor < len(lines) and (not lines[cursor].strip() or lines[cursor][0] in " \t"):
            block.append(lines[cursor])
            cursor += 1
        while block and not block[-1].strip():
            block.pop()

        if value in ("|", "|-", "|+", ">", ">-", ">+"):
            result[key] = _block_scalar(block, folded=value.startswith(">"))
        elif value == "":
            result[key] = _parse_nested(block, lineno + 1) if block else None
        else:
            scalar = _scalar(value, lineno)
            if block:
                if not isinstance(scalar, str):
                    raise FrontmatterError(f"{key} 的值后面还有缩进内容，无法解析", lineno + 1)
                scalar = " ".join([scalar] + [item.strip() for item in block if item.strip()])
            result[key] = scalar
        index = cursor
    return result


def _dedent(block: list[str]) -> list[str]:
    widths = [len(line) - len(line.lstrip(" \t")) for line in block if line.strip()]
    width = min(widths) if widths else 0
    return [line[width:] if line.strip() else "" for line in block]


def _parse_nested(block: list[str], first_line: int) -> Any:
    body = _dedent(block)
    first = next(line for line in body if line.strip())
    if first.startswith("- ") or first == "-":
        items: list[Any] = []
        for offset, line in enumerate(body):
            if not line.strip() or line.strip().startswith("#"):
                continue
            if not (line.startswith("- ") or line == "-"):
                raise FrontmatterError("列表里每一项都要以 \"- \" 开头，且不支持列表里放映射", first_line + offset)
            items.append(_scalar(line[2:].strip(), first_line + offset))
        return items
    return parse_block(body, first_line=first_line)


def _block_scalar(block: list[str], folded: bool) -> str:
    body = _dedent(block)
    if not folded:
        return "\n".join(body).rstrip()
    paragraphs: list[str] = []
    current: list[str] = []
    for line in body:
        if line.strip():
            current.append(line.strip())
        elif current:
            paragraphs.append(" ".join(current))
            current = []
    if current:
        paragraphs.append(" ".join(current))
    return "\n".join(paragraphs).rstrip()


def _strip_comment(value: str) -> str:
    quote = None
    for position, char in enumerate(value):
        if quote:
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == "#" and position > 0 and value[position - 1] in " \t":
            return value[:position].rstrip()
    return value


def _scalar(value: str, lineno: int | None = None) -> Any:
    value = _strip_comment(value.strip())
    if value == "":
        return ""
    if value.startswith("[") and value.endswith("]"):
        return [_scalar(item, lineno) for item in _split_inline(value[1:-1], lineno) if item.strip() != ""]
    if value.startswith('"'):
        if not value.endswith('"') or len(value) == 1:
            raise FrontmatterError("双引号没有闭合", lineno)
        try:
            return json.loads(value)
        except ValueError as error:
            raise FrontmatterError(f"双引号字符串转义不合法：{error}", lineno) from None
    if value.startswith("'"):
        if not value.endswith("'") or len(value) == 1:
            raise FrontmatterError("单引号没有闭合", lineno)
        return value[1:-1].replace("''", "'")
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if lowered in ("null", "~"):
        return None
    if _INT_RE.match(value):
        return int(value)
    if value.startswith(("{", "&", "*", "!")):
        raise FrontmatterError(f"不支持的 YAML 写法：{value[:20]}", lineno)
    return value


def _split_inline(text: str, lineno: int | None) -> list[str]:
    items: list[str] = []
    current = ""
    quote = None
    for char in text:
        if quote:
            current += char
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
            current += char
        elif char == ",":
            items.append(current.strip())
            current = ""
        elif char in "[]{}":
            raise FrontmatterError("行内列表不支持嵌套", lineno)
        else:
            current += char
    if quote:
        raise FrontmatterError("行内列表里的引号没有闭合", lineno)
    items.append(current.strip())
    return items
