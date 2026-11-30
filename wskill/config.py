"""分层配置：仓库默认层 + 个人覆盖层；物料选择（include / visibility）、偏好、场景。

两层文件格式相同::

    {
      "version": 1,
      "harness": {
        "packages": {
          "<包>": {
            "include": true,                                  # 包级：选中整包，以后新加的也算
            "agentsMd": {"include": false},                   # 包说明单独开关
            "skills": {"<名>": {"include": true, "visibility": "visible"}},
            "rules":  {"<id>": {...}},
            "docs":   {"<键>": {...}}
          }
        }
      },
      "preferences": {"<包>": {"<偏好名>": <值>}},            # 只在个人层
      "scene": "zero",                                         # 只在个人层，零注入标记
      "scenes": {"<标识>": {"name": "...", "harness": {...}}}  # 只在个人层，个人场景
    }

- 默认层：仓库根 ``wskill.config.json``（跟 Git 走，项目默认）
- 个人层：``$WSKILL_HOME/personal.json``，默认 ``~/.wskill/personal.json``（所有 checkout 共用）

合并规则：

1. 每份物料的每一项分开合并：个人层写了用个人层，没写用默认层。
2. 合并后：单项 include 优先于包级 include，都没写就是不选。
3. visibility 两层都没写，用源文件头部的 defaultVisibility，再没有是 searchable。
4. 包说明只有 include；没写单项时跟随包级。
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from wskill.common import Diagnostic, ensure_dir
from wskill.materials import VISIBILITIES, Library, Material

DEFAULT_FILE = "wskill.config.json"
GROUPS = {"skill": "skills", "rule": "rules", "doc": "docs"}
BUILTIN_SCENES = {
    "default": "默认：清掉个人选择，回到仓库默认层",
    "zero": "零注入：不改选择；Skill 只能手动调用，不生成 Rule/Doc 索引和包说明",
    "all": "全选：每个包整包选中；只有 visible 的进索引",
}


class ConfigError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def home() -> Path:
    return Path(os.environ.get("WSKILL_HOME") or Path.home() / ".wskill")


def personal_path() -> Path:
    return home() / "personal.json"


def _read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ConfigError("CONFIG_UNREADABLE", f"{path} 不是合法 JSON：{error}")
    if not isinstance(data, dict):
        raise ConfigError("CONFIG_UNREADABLE", f"{path} 顶层要是对象")
    return data


def read_default(root: Path) -> dict[str, Any]:
    return _read(root / DEFAULT_FILE)


def read_personal() -> dict[str, Any]:
    return _read(personal_path())


def write_personal(document: dict[str, Any]) -> Path:
    path = personal_path()
    ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(prefix=".personal-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(document, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return path


def validate_harness(harness: Any, where: str) -> list[Diagnostic]:
    diags: list[Diagnostic] = []
    if harness is None:
        return diags
    if not isinstance(harness, dict) or set(harness) - {"packages"}:
        return [Diagnostic(where, "HARNESS_INVALID", "harness 只能有 packages")]
    packages = harness.get("packages", {})
    if not isinstance(packages, dict):
        return [Diagnostic(where, "HARNESS_INVALID", "harness.packages 要是对象")]
    for pkg, sel in packages.items():
        at = f"{where}#packages.{pkg}"
        if not isinstance(sel, dict) or set(sel) - {"include", "agentsMd", "skills", "rules", "docs"}:
            diags.append(Diagnostic(at, "SELECTION_INVALID", "包选择只能有 include、agentsMd、skills、rules、docs"))
            continue
        if "include" in sel and not isinstance(sel["include"], bool):
            diags.append(Diagnostic(at, "SELECTION_INVALID", "include 只能是 true/false"))
        agents_md = sel.get("agentsMd")
        if agents_md is not None and (not isinstance(agents_md, dict) or set(agents_md) - {"include"}):
            diags.append(Diagnostic(at, "SELECTION_INVALID", "agentsMd 只能有 include"))
        for group in ("skills", "rules", "docs"):
            items = sel.get(group, {})
            if not isinstance(items, dict):
                diags.append(Diagnostic(f"{at}.{group}", "SELECTION_INVALID", f"{group} 要是对象"))
                continue
            for key, item in items.items():
                if not isinstance(item, dict) or set(item) - {"include", "visibility"} or \
                        ("include" in item and not isinstance(item["include"], bool)) or \
                        ("visibility" in item and item["visibility"] not in VISIBILITIES):
                    diags.append(Diagnostic(f"{at}.{group}.{key}", "SELECTION_INVALID",
                                            "单项只能有 include（布尔）和 visibility（visible/searchable/hidden）"))
    return diags


def _item(document: dict[str, Any], pkg: str, group: str, key: str) -> dict[str, Any]:
    sel = (((document.get("harness") or {}).get("packages") or {}).get(pkg) or {})
    if group == "agentsMd":
        return sel.get("agentsMd") or {}
    return (sel.get(group) or {}).get(key) or {}


def _pkg_include(document: dict[str, Any], pkg: str) -> bool | None:
    sel = (((document.get("harness") or {}).get("packages") or {}).get(pkg) or {})
    value = sel.get("include")
    return value if isinstance(value, bool) else None


def select(material: Material, default: dict[str, Any], personal: dict[str, Any]) -> tuple[bool, str]:
    """返回 (是否选中, visibility)。包说明的 visibility 固定为 visible。"""
    pkg = material.package or ""
    group = "agentsMd" if material.kind == "agents-md" else GROUPS.get(material.kind, "")
    key = material.key
    mine, team = _item(personal, pkg, group, key), _item(default, pkg, group, key)
    include = mine.get("include", team.get("include"))
    if include is None:
        pkg_inc = _pkg_include(personal, pkg)
        include = pkg_inc if pkg_inc is not None else _pkg_include(default, pkg)
    if material.kind == "agents-md":
        return bool(include), "visible"
    visibility = mine.get("visibility", team.get("visibility"))
    if visibility is None:
        visibility = material.meta.get("defaultVisibility") or "searchable"
    if visibility not in VISIBILITIES:
        visibility = "searchable"
    return bool(include), visibility


def effective(library: Library, personal: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], list[Diagnostic]]:
    """每份包内物料的生效选择。物料无效（有 error）时 include=False 并带 skipped 原因。"""
    root = library.root
    diags: list[Diagnostic] = []
    try:
        default = read_default(root)
    except ConfigError as error:
        return [], [Diagnostic(DEFAULT_FILE, error.code, str(error))]
    if personal is None:
        try:
            personal = read_personal()
        except ConfigError as error:
            return [], [Diagnostic(str(personal_path()), error.code, str(error))]
    diags += validate_harness(default.get("harness"), DEFAULT_FILE)
    diags += validate_harness(personal.get("harness"), "personal.json")
    known = set(library.packages)
    for where, document in ((DEFAULT_FILE, default), ("personal.json", personal)):
        for pkg in ((document.get("harness") or {}).get("packages") or {}):
            if pkg not in known:
                diags.append(Diagnostic(where, "UNKNOWN_PACKAGE", f"选择里的包不存在：{pkg}", level="warning"))
    rows = []
    for material in library.packaged():
        include, visibility = select(material, default, personal)
        row = {**material.to_dict(), "include": include, "visibility": visibility}
        if include and not material.valid:
            row["include"] = False
            row["skipped"] = "物料检查有 error，已跳过；先跑 wskill check 修好"
        rows.append(row)
    return rows, diags


# ---------------------------------------------------------------- 偏好

def preference_declarations(library: Library) -> dict[str, dict[str, Any]]:
    return {f"{pkg}/{name}": decl for pkg, package in library.packages.items()
            for name, decl in package.preferences.items()}


def parse_value(decl: dict[str, Any], raw: Any) -> Any:
    if decl["type"] == "boolean":
        if isinstance(raw, bool):
            return raw
        if str(raw).lower() in ("true", "1", "yes", "on"):
            return True
        if str(raw).lower() in ("false", "0", "no", "off"):
            return False
        raise ConfigError("PREF_VALUE", "boolean 偏好只能是 true 或 false")
    if raw not in decl["options"]:
        raise ConfigError("PREF_VALUE", f"可选值：{', '.join(decl['options'])}")
    return raw


def pref_list(library: Library, personal: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    personal = read_personal() if personal is None else personal
    stored = personal.get("preferences") or {}
    items = []
    for full, decl in sorted(preference_declarations(library).items()):
        pkg, name = full.split("/", 1)
        entry = {"name": full, "type": decl["type"], "description": decl["description"], "default": decl["default"]}
        if decl["type"] == "enum":
            entry["options"] = decl["options"]
        raw = (stored.get(pkg) or {}).get(name, _missing := object())
        if raw is _missing:
            entry.update(value=decl["default"], source="default")
        else:
            try:
                entry.update(value=parse_value(decl, raw), source="personal")
            except ConfigError as error:
                entry.update(value=None, source="invalid", error=str(error))
        items.append(entry)
    return items


def pref_get(library: Library, full: str) -> Any:
    for entry in pref_list(library):
        if entry["name"] == full:
            if entry["source"] == "invalid":
                raise ConfigError("PREF_INVALID", f"{full} 的个人值不合法：{entry['error']}；用 pref set 重设")
            return entry["value"]
    raise ConfigError("PREF_UNDECLARED", f"偏好未声明：{full}；用 wskill pref list 看全名")


def pref_set(library: Library, full: str, raw: Any) -> Any:
    decl = preference_declarations(library).get(full)
    if decl is None:
        raise ConfigError("PREF_UNDECLARED", f"偏好未声明：{full}")
    value = parse_value(decl, raw)
    pkg, name = full.split("/", 1)
    personal = read_personal()
    personal.setdefault("version", 1)
    personal.setdefault("preferences", {}).setdefault(pkg, {})[name] = value
    write_personal(personal)
    return value


# ---------------------------------------------------------------- 场景

def _selection_signature(harness: Any) -> str:
    return json.dumps(harness or {}, sort_keys=True, ensure_ascii=False)


def current_scene(library: Library, personal: dict[str, Any] | None = None) -> str:
    personal = read_personal() if personal is None else personal
    if personal.get("scene") == "zero":
        return "zero"
    mine = personal.get("harness")
    if not mine or mine == {} or mine == {"packages": {}}:
        return "default"
    if _selection_signature(mine) == _selection_signature(_all_harness(library)):
        return "all"
    for key, scene in (personal.get("scenes") or {}).items():
        if _selection_signature(scene.get("harness")) == _selection_signature(mine):
            return key
    return "custom"


def _all_harness(library: Library) -> dict[str, Any]:
    return {"packages": {pkg: {"include": True} for pkg in sorted(library.packages)}}


def scene_target(library: Library, key: str, personal: dict[str, Any]) -> dict[str, Any]:
    """返回切到这个场景后的个人文档（不写盘）。"""
    document = json.loads(json.dumps(personal))
    if key == "zero":
        document["scene"] = "zero"
        return document
    document.pop("scene", None)
    if key == "default":
        document["harness"] = {}
    elif key == "all":
        document["harness"] = _all_harness(library)
    else:
        scene = (personal.get("scenes") or {}).get(key)
        if scene is None:
            raise ConfigError("SCENE_NOT_FOUND", f"没有场景：{key}；wskill scene list 看看")
        document["harness"] = json.loads(json.dumps(scene["harness"]))
    return document


def scene_diff(library: Library, before: dict[str, Any], after: dict[str, Any]) -> list[dict[str, Any]]:
    old, _ = effective(library, before)
    new, _ = effective(library, after)
    index = {(r["kind"], r["package"], r["key"]): r for r in old}
    changes = []
    for row in new:
        prev = index.get((row["kind"], row["package"], row["key"]))
        if prev and (prev["include"], prev["visibility"]) != (row["include"], row["visibility"]):
            changes.append({"kind": row["kind"], "package": row["package"], "key": row["key"],
                            "from": f"{'装' if prev['include'] else '不装'}/{prev['visibility']}",
                            "to": f"{'装' if row['include'] else '不装'}/{row['visibility']}"})
    if before.get("scene") != after.get("scene"):
        changes.append({"kind": "scene", "package": None, "key": "zero",
                        "from": str(before.get("scene") == "zero"), "to": str(after.get("scene") == "zero")})
    return changes


def scene_save(library: Library, key: str, name: str, force: bool = False) -> dict[str, Any]:
    if key in BUILTIN_SCENES:
        raise ConfigError("SCENE_RESERVED", f"{key} 是内置场景，换个标识")
    personal = read_personal()
    scenes = personal.setdefault("scenes", {})
    if key in scenes and not force:
        raise ConfigError("SCENE_EXISTS", f"场景 {key} 已存在；覆盖加 --force")
    scenes[key] = {"name": name, "harness": json.loads(json.dumps(personal.get("harness") or {}))}
    personal.setdefault("version", 1)
    write_personal(personal)
    return scenes[key]


def scene_delete(key: str) -> None:
    personal = read_personal()
    if key not in (personal.get("scenes") or {}):
        raise ConfigError("SCENE_NOT_FOUND", f"没有个人场景：{key}")
    del personal["scenes"][key]
    write_personal(personal)
