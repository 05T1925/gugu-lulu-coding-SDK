"""wskill 自己产生的记录写在哪：交付记录（含决策账本、工作流阶段）和门禁记录。

wskill 管理的项目（有 ``.wskill/gate.json`` 或 ``wskill.config.json``，``wskill init`` 会生成并在 .gitignore 里忽略记录）
照旧写在仓库里：``<仓库>/deliveries/``、``<仓库>/.wskill/last-gate.local.json``。

别人的仓库里这些路径既不属于对方，也没被 Git 忽略：写进去就会出现在对方的 ``git status`` 里，
一次 ``git add -A`` 就提交上去了。所以默认规则是：

1. 显式指定优先：命令行 ``--records 目录``，其次环境变量 ``WSKILL_RECORDS_DIR``。
2. 不是 Git 仓库：写在根目录（和以前一样）。
3. wskill 管理的项目，或这些路径在这个仓库里本来就会被 Git 忽略（比如在 ``.git/info/exclude`` 里加了）：写仓库内。
4. 其他情况（别人的仓库）：写到仓库外 ``$WSKILL_HOME/state/<仓库名>-<哈希>/``。

仓库外的布局：交付记录按仓库（同一仓库的多个 worktree 共用）放 ``deliveries/``；
门禁记录按 worktree 放 ``gates/<目录名>-<哈希>.local.json``（门禁验证的是某个 worktree 的内容）。
仓库外的门禁配置可以放 ``<记录目录>/gate.json``，仓库里没有 ``.wskill/gate.json`` 时会用它。
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

from wskill.common import run_git

ENV = "WSKILL_RECORDS_DIR"
IN_REPO_GATE_RECORD = ".wskill/last-gate.local.json"
PROBES = ("deliveries/probe/manifest.json", IN_REPO_GATE_RECORD)
MANAGED_MARKERS = (".wskill/gate.json", "wskill.config.json")


@dataclass
class Location:
    repo_root: Path          # 代码所在的根（门禁快照按它算）
    records_root: Path       # deliveries/ 的父目录
    gate_record: Path        # 门禁记录文件
    mode: str                # explicit / env / not-git / managed / ignored / outside
    note: str

    @property
    def outside(self) -> bool:
        return not _is_within(self.records_root, self.repo_root)

    def gate_config(self) -> Path | None:
        """仓库里没有 .wskill/gate.json 时，记录目录里的 gate.json。"""
        if (self.repo_root / ".wskill" / "gate.json").is_file():
            return None
        candidate = self.records_root / "gate.json"
        return candidate if self.outside and candidate.is_file() else None

    def to_dict(self) -> dict[str, str]:
        return {"mode": self.mode, "records": str(self.records_root), "gateRecord": str(self.gate_record),
                "note": self.note}


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _slug(path: Path) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", path.name).strip("-") or "repo"
    return f"{name}-{hashlib.sha1(str(path.resolve()).encode('utf-8')).hexdigest()[:8]}"


def state_home() -> Path:
    from wskill.config import home

    return home() / "state"


def _explicit(repo_root: Path, directory: Path, mode: str, note: str) -> Location:
    directory = directory.expanduser().resolve()
    inside = _is_within(directory, repo_root)
    gate_record = (repo_root / IN_REPO_GATE_RECORD) if directory == repo_root.resolve() \
        else directory / "gates" / f"{_slug(repo_root)}.local.json"
    if inside and directory != repo_root.resolve():
        note += "；注意：这个目录在仓库里，记录会出现在 git status 里，除非它被忽略"
    return Location(repo_root, directory, gate_record, mode, note)


def locate(repo_root: Path, explicit: str | None = None) -> Location:
    repo_root = repo_root.resolve()
    if explicit:
        return _explicit(repo_root, Path(explicit), "explicit", "--records 指定")
    if os.environ.get(ENV):
        return _explicit(repo_root, Path(os.environ[ENV]), "env", f"环境变量 {ENV} 指定")
    in_repo = Location(repo_root, repo_root, repo_root / IN_REPO_GATE_RECORD, "", "")
    try:
        top = run_git(repo_root, ["rev-parse", "--show-toplevel"]).strip()
    except RuntimeError:
        in_repo.mode, in_repo.note = "not-git", "不是 Git 仓库，写在根目录"
        return in_repo
    if any((repo_root / marker).is_file() for marker in MANAGED_MARKERS):
        in_repo.mode, in_repo.note = "managed", "wskill 管理的项目，写仓库内"
        return in_repo
    ignored = run_git(repo_root, ["check-ignore", "--no-index", *PROBES], check=False).split()
    if len(ignored) == len(PROBES):
        in_repo.mode, in_repo.note = "ignored", "记录路径在这个仓库里会被 Git 忽略，写仓库内"
        return in_repo
    common = run_git(repo_root, ["rev-parse", "--path-format=absolute", "--git-common-dir"], check=False).strip()
    repo_home = Path(common).parent if common else Path(top)
    records = state_home() / _slug(repo_home)
    return Location(repo_root, records, records / "gates" / f"{_slug(repo_root)}.local.json", "outside",
                    "不是 wskill 管理的仓库、记录路径也没被忽略：写到仓库外，不进对方的 Git 树")
