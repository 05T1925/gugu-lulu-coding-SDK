"""测试共用：临时仓库、git 调用、CLI 调用。"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from wskill import cli


def git(root: Path, *args: str) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    completed = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, env=env, check=True)
    return completed.stdout


class TempRepo:
    """with TempRepo() as repo：建一个带初始提交的 git 仓库。"""

    def __init__(self, git_init: bool = True):
        self.git_init = git_init

    def __enter__(self) -> Path:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name).resolve()
        if self.git_init:
            git(root, "init", "-q", "-b", "main")
            git(root, "config", "commit.gpgsign", "false")
            git(root, "config", "core.hooksPath", "/dev/null")
            (root / "README.md").write_text("demo\n", encoding="utf-8")
            git(root, "add", ".")
            git(root, "commit", "-q", "-m", "init")
        return root

    def __exit__(self, *exc: Any) -> None:
        self._tmp.cleanup()


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run_cli(*argv: str, stdin: str = "") -> tuple[int, dict[str, Any]]:
    """以 --json 跑 CLI，返回 (退出码, 解析后的 JSON)。"""
    out = io.StringIO()
    old_stdin = os.sys.stdin
    os.sys.stdin = io.StringIO(stdin)
    try:
        with contextlib.redirect_stdout(out):
            code = cli.main([*argv, "--json"])
    finally:
        os.sys.stdin = old_stdin
    text = out.getvalue().strip().splitlines()
    return code, json.loads(text[-1]) if text else {}
