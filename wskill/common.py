"""各模块共用的小工具：诊断结构、仓库根定位、JSON 输出、git 调用。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

ROOT_MARKERS = (".wskill", ".git")


@dataclass
class Diagnostic:
    """一条检查结果。level 只有 error 与 warning；error 让命令失败，warning 只提示。"""

    path: str
    code: str
    message: str
    level: str = "error"
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if data["line"] is None:
            data.pop("line")
        return data

    def render(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else self.path
        return f"[{self.level}] {where} {self.code}: {self.message}"


@dataclass
class Report:
    """命令的统一结果：ok 只看有没有 error 级诊断。"""

    command: str
    diagnostics: list[Diagnostic] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not any(item.level == "error" for item in self.diagnostics)

    def extend(self, items: Iterable[Diagnostic]) -> None:
        self.diagnostics.extend(items)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "command": self.command,
            "errors": sum(1 for item in self.diagnostics if item.level == "error"),
            "warnings": sum(1 for item in self.diagnostics if item.level == "warning"),
            "diagnostics": [item.to_dict() for item in self.diagnostics],
            **self.data,
        }


def find_root(start: str | os.PathLike | None = None, markers: Sequence[str] = ROOT_MARKERS) -> Path:
    """从 start 往上找第一个带 marker 的目录；都找不到时返回 start 本身。"""
    current = Path(start or os.getcwd()).resolve()
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in markers):
            return candidate
    return current


def package_root() -> Path:
    """wentao-skill 仓库本身的根目录（wskill 包的上一级）。"""
    return Path(__file__).resolve().parent.parent


def emit(payload: dict[str, Any], as_json: bool, lines: Iterable[str] = ()) -> None:
    """--json 时打印一行 JSON，否则打印人读的行。"""
    if as_json:
        print(json.dumps(payload, ensure_ascii=False))
        return
    for line in lines:
        print(line)


def run_git(root: Path, args: Sequence[str], check: bool = True) -> str:
    completed = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=False
    )
    if check and completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip() or "git 命令失败"
        raise RuntimeError(f"git {' '.join(args)}：{detail}")
    return completed.stdout


def ensure_dir(path: Path) -> Path:
    """建目录（含父目录）；已经是目录就什么都不做。

    一些沙箱或文件系统包装层在目录已存在时仍会报 EEXIST（即使传了 exist_ok），这里统一兜住。
    """
    if path.is_dir():
        return path
    try:
        path.mkdir(parents=True, exist_ok=True)
    except FileExistsError:
        if not path.is_dir():
            raise
    return path


def relpath(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def eprint(*args: Any) -> None:
    print(*args, file=sys.stderr)
