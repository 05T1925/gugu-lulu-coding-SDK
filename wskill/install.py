"""把投影好的 Skill 以软链装到各 Agent 宿主的用户级 Skill 目录，让所有项目都能用。

前提：先在本仓库 ``wskill apply``，按你的选择投影出 ``.agents/skills/<名>/``。
install 只把这些投影目录软链出去，所以「装哪些」由选择决定，改选择 + apply 就生效。

- 默认只打印计划，``--apply`` 才执行。
- 只建软链，不复制；目标位置已有同名的**别的东西**时报冲突并跳过，绝不删除或覆盖。
  冲突时按目录内容指纹说明副本与本仓是否一致（``same_content``），便于发现旧副本。
- 投影里已经没有的 Skill（取消选择了），对应的软链在 ``--apply`` 时清掉（只清指向本仓的）。
- ``--uninstall`` 只删除指向本仓的软链。
- 宿主目录见 ``HOSTS``，可用环境变量 ``WSKILL_HOST_<NAME>`` 覆盖。
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

from wskill.common import ensure_dir, package_root

HOSTS = {
    "claude": "~/.claude/skills",
    "codex": "~/.codex/skills",
    "agents": "~/.agents/skills",
    "workbuddy": "~/.workbuddy/skills",
}
BIN_DIR = "~/.local/bin"


def host_dir(name: str) -> Path:
    override = os.environ.get(f"WSKILL_HOST_{name.upper()}")
    return Path(os.path.expanduser(override or HOSTS[name]))


def _points_into(link: Path, base: Path) -> bool:
    real = os.path.realpath(link)
    base_real = os.path.realpath(base)
    return real == base_real or real.startswith(base_real + os.sep)


def tree_digest(directory: Path) -> str | None:
    """目录内容指纹：相对路径 + 每个文件的 SHA-256，忽略点开头的文件。读不了返回 None。

    用来判断宿主里同名的 Skill 副本和本仓是不是同一份：commit 号或某段文字相同都不能证明全量一致。
    """
    digest = hashlib.sha256()
    try:
        files = sorted(p for p in Path(directory).rglob("*")
                       if p.is_file() and not any(part.startswith(".") for part in p.relative_to(directory).parts))
        for path in files:
            digest.update(path.relative_to(directory).as_posix().encode("utf-8") + b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).hexdigest().encode("ascii") + b"\n")
    except OSError:
        return None
    return digest.hexdigest()


def _conflict_note(target: Path, source: Path) -> dict[str, Any]:
    if not target.is_dir():
        return {"note": "已有同名的非目录项，跳过", "same_content": None}
    same = tree_digest(target) == tree_digest(source)
    if same:
        return {"note": "已有同名副本，内容与本仓一致；可删掉副本改用软链，避免以后分叉", "same_content": True}
    return {"note": "已有同名副本，内容与本仓不同（可能是旧版或别人的同名 Skill），跳过；要用本仓版本先自行移走",
            "same_content": False}


def projected(root: Path) -> list[Path]:
    folder = root / ".agents" / "skills"
    if not folder.is_dir():
        return []
    return sorted(child for child in folder.iterdir()
                  if child.is_dir() and not child.name.startswith(".") and (child / "SKILL.md").is_file())


def plan(hosts: list[str], only: list[str] | None = None, uninstall: bool = False,
         with_bin: bool = False, root: Path | None = None) -> list[dict[str, Any]]:
    root = (root or package_root()).resolve()
    actions: list[dict[str, Any]] = []
    sources = [p for p in projected(root) if not only or p.name in only]
    names = {p.name for p in sources}
    for host in hosts:
        base = host_dir(host)
        for source in sources:
            target = base / source.name
            entry = {"host": host, "skill": source.name, "target": str(target), "source": str(source)}
            if uninstall:
                if target.is_symlink() and _points_into(target, root):
                    actions.append({**entry, "action": "unlink"})
                continue
            if target.is_symlink() and os.path.realpath(target) == os.path.realpath(source):
                actions.append({**entry, "action": "ok", "note": "已安装"})
            elif target.exists() or target.is_symlink():
                actions.append({**entry, "action": "conflict", **_conflict_note(target, source)})
            else:
                actions.append({**entry, "action": "link"})
        if base.is_dir() and not only:
            for stale in sorted(base.iterdir()):
                if stale.name in names or not stale.is_symlink() or not _points_into(stale, root):
                    continue
                actions.append({"host": host, "skill": stale.name, "target": str(stale), "source": "",
                                "action": "unlink", "note": "" if uninstall else "已不在投影里"})
    if with_bin:
        source = root / "bin" / "wskill"
        target = Path(os.path.expanduser(BIN_DIR)) / "wskill"
        entry = {"host": "bin", "skill": "wskill", "target": str(target), "source": str(source)}
        if uninstall:
            if target.is_symlink() and _points_into(target, root):
                actions.append({**entry, "action": "unlink"})
        elif target.is_symlink() and os.path.realpath(target) == os.path.realpath(source):
            actions.append({**entry, "action": "ok", "note": "已安装"})
        elif target.exists() or target.is_symlink():
            actions.append({**entry, "action": "conflict", "note": "已有同名命令，跳过"})
        else:
            actions.append({**entry, "action": "link"})
    return actions


def apply(actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    done = []
    for item in actions:
        target = Path(item["target"])
        try:
            if item["action"] == "link":
                ensure_dir(target.parent)
                target.symlink_to(item["source"], target_is_directory=Path(item["source"]).is_dir())
                done.append({**item, "result": "linked"})
            elif item["action"] == "unlink":
                target.unlink()
                done.append({**item, "result": "unlinked"})
            else:
                done.append({**item, "result": item["action"]})
        except OSError as error:
            done.append({**item, "result": "failed", "note": str(error)})
    return done
