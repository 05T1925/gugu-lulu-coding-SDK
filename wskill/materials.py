"""读取和检查物料：包信息、Skill、Rule、Doc、包说明、偏好声明，以及仓库级的经验卡片。

包的目录约定（``packages/<包>/``）::

    package-info.json      必有：name、description，可写 maintainers
    AGENTS.md              包说明，选中后拼进 AGENTS.gen.md
    preferences.json       偏好声明（只支持 boolean 和 enum）
    skills/<名>/SKILL.md    Skill，目录名 = name
    rules/**/*.md          Rule，靠头部 id 认
    docs/<文档>.md          一个文件一份 Doc
    docs/<主题>/index.md    一个目录一份 Doc，目录里其他 .md 跟着它
    （docs/、rules/ 里的 README.md 只当导航，不算物料）

经验卡片在仓库根的 ``notes/lessons/*.md``，不属于任何包、不投影。

检查分两级：能做到不漏、不误伤的进 error，让 ``wskill check`` 失败；
会漏或要靠判断的只做 warning，不拦。
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from wskill import frontmatter
from wskill.common import Diagnostic, relpath

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PREF_NAME_RE = re.compile(r"^[a-z][a-z0-9-]*(?:\.[A-Za-z][A-Za-z0-9-]*)+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LINK_RE = re.compile(r"\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+[^)]*)?\)")
DESC_MAX = 1024
DESC_SOFT_MIN = 20
BODY_SOFT_LIMIT = 500
# 一些宿主的 Skill 加载器按字节截断或直接拒载（实测见过 16 KiB 上限）。中文一字 3 字节，
# 500 行中文远超这个数，所以行数上限拦不住，要单独按字节提示。
SKILL_BYTES_SOFT_LIMIT = 16384
RULE_LEVELS = ("must", "should")
VISIBILITIES = ("visible", "searchable", "hidden")
LESSON_KINDS = ("pattern", "pitfall", "rule", "tool", "decision")
# 经验卡正文固定四节；模板里的占位文字（与 lessons.TEMPLATE 一致）留在卡里说明还没写完。
LESSON_SECTIONS = ("背景", "要点", "证据", "怎么用")
LESSON_PLACEHOLDERS = ("（在什么场景下遇到", "（可复核的出处", "下次遇到 ___ 时")
# 「怎么用」要落到可执行动作；这些说法只表达态度，给不出动作。
VAGUE_ADVICE_RE = re.compile(r"要注意|要重视|注意一下|值得关注|引起重视|需要关注")
# Rule 头部认识的字段；when 的维度与 rules.TaskProfile 一致（rules.py 从这里取）。
RULE_KEYS = ("id", "level", "description", "defaultVisibility", "when", "always", "phases", "requires",
             "verification", "metadata")
WHEN_KEYS = ("operations", "languages", "surfaces", "effects", "platforms", "phase")
# 正文里提到的物料：经验卡编号、Rule `id`、Skill `name`。「由原 L0xxx 并入」是溯源标记，不算引用。
LESSON_REF_RE = re.compile(r"(?<![A-Za-z0-9])(L\d{4})(?![0-9])")
LESSON_TRACE_RE = re.compile(r"原 L\d{4}")
NAMED_REF_RE = re.compile(r"(Rule|Skill) `([a-z0-9][a-z0-9-]*)`")
# 一个文件吸收的卡太多，读起来容易变成长文：到这个数就提示回看，必要时拆回
MERGE_MARK_RE = re.compile(r"由原\s*((?:L\d{4,}[\s、，,和与]*)+)并入")
MERGE_TARGET_LIMIT = 4
KINDS = ("skill", "rule", "doc", "agents-md")
NAVIGATION = {"README.md", "readme.md"}


@dataclass
class Material:
    kind: str
    package: str | None
    key: str
    path: str
    description: str = ""
    meta: dict[str, Any] = field(default_factory=dict)
    body: str = ""
    files: list[str] = field(default_factory=list)
    valid: bool = True
    body_line: int = 1

    @property
    def name(self) -> str:
        return self.key

    @property
    def level(self) -> str | None:
        return self.meta.get("level") if self.kind == "rule" else None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "kind": self.kind, "package": self.package, "key": self.key,
            "path": self.path, "description": self.description,
        }
        if self.kind == "rule":
            data["level"] = self.level
        if self.kind == "lesson":
            data["lessonKind"] = self.meta.get("kind")
            data["tags"] = self.meta.get("tags")
        if "defaultVisibility" in self.meta:
            data["defaultVisibility"] = self.meta["defaultVisibility"]
        return data


# ---------------------------------------------------------------- 标签词表

class Tags:
    """中央标签词表（spec/tags.json）。"""

    def __init__(self, dimensions: dict[str, set[str]]):
        self.dimensions = dimensions

    @classmethod
    def load(cls, root: Path) -> tuple["Tags", list[Diagnostic]]:
        path = root / "spec" / "tags.json"
        diags: list[Diagnostic] = []
        if not path.is_file():
            return cls({}), [Diagnostic("spec/tags.json", "TAGS_MISSING", "没有标签词表，metadata 不做取值检查",
                                        level="warning")]
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            dims = {name: set(spec["values"]) for name, spec in data["dimensions"].items()}
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            return cls({}), [Diagnostic("spec/tags.json", "TAGS_INVALID", f"词表格式不对：{error}")]
        for name, values in dims.items():
            if "any" in values:
                diags.append(Diagnostic("spec/tags.json", "TAGS_RESERVED", f"{name} 里不要登记 any，它是保留值"))
        if "purpose" in dims and "general" not in dims["purpose"]:
            diags.append(Diagnostic("spec/tags.json", "TAGS_GENERAL", "purpose 维必须有 general"))
        return cls(dims), diags


def check_metadata(meta: dict[str, Any], rel: str, tags: Tags, diags: list[Diagnostic]) -> None:
    """metadata 每一维都要写；值只能来自词表；any 单独写；purpose 不用 any、general 单独写。"""
    if not tags.dimensions:
        return
    metadata = meta.get("metadata")
    if not isinstance(metadata, dict):
        diags.append(Diagnostic(rel, "METADATA_MISSING",
                                f"缺 metadata；{len(tags.dimensions)} 维都要写：{', '.join(tags.dimensions)}"))
        return
    for dim, allowed in tags.dimensions.items():
        values = metadata.get(dim)
        if not isinstance(values, list) or not values or not all(isinstance(v, str) for v in values):
            diags.append(Diagnostic(rel, "METADATA_DIM", f"metadata.{dim} 要写成非空列表，比如 [any]"))
            continue
        if len(set(values)) != len(values):
            diags.append(Diagnostic(rel, "METADATA_DUP", f"metadata.{dim} 有重复值"))
        if "any" in values:
            if dim == "purpose":
                diags.append(Diagnostic(rel, "METADATA_ANY", "purpose 不用 any；普通物料写 [general]"))
            elif len(values) > 1:
                diags.append(Diagnostic(rel, "METADATA_ANY", f"metadata.{dim} 的 any 要单独写"))
            continue
        if dim == "purpose" and "general" in values and len(values) > 1:
            diags.append(Diagnostic(rel, "METADATA_GENERAL", "purpose 的 general 单独写，不和特殊用途混写"))
        unknown = [v for v in values if v not in allowed]
        if unknown:
            diags.append(Diagnostic(rel, "METADATA_VALUE",
                                    f"metadata.{dim} 的取值不在词表里：{', '.join(unknown)}；用 wskill tags {dim} 查可选值"))
    extra = sorted(set(metadata) - set(tags.dimensions))
    if extra:
        diags.append(Diagnostic(rel, "METADATA_UNKNOWN", f"metadata 有词表里没有的维度：{', '.join(extra)}"))


# ---------------------------------------------------------------- 通用检查

def _load(path: Path, root: Path, diags: list[Diagnostic]) -> tuple[dict[str, Any], str, int] | None:
    rel = relpath(path, root)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        diags.append(Diagnostic(rel, "READ_FAILED", f"读不了文件：{error}"))
        return None
    try:
        fm_text, body, body_line = frontmatter.split(text)
        if fm_text is None:
            diags.append(Diagnostic(rel, "NO_FRONTMATTER", "文件开头缺少 --- 包起来的头部", line=1))
            return None
        meta = frontmatter.parse_block(fm_text.splitlines(), first_line=2)
    except frontmatter.FrontmatterError as error:
        diags.append(Diagnostic(rel, "BAD_FRONTMATTER", str(error), line=error.line))
        return None
    return meta, body, body_line


def check_description(value: Any, rel: str, diags: list[Diagnostic], field_name: str = "description") -> str:
    if not isinstance(value, str) or not value.strip():
        diags.append(Diagnostic(rel, "DESCRIPTION_MISSING", f"{field_name} 必填：写清能做什么、什么时候用"))
        return ""
    text = value.strip()
    length = len(text)  # Python 的 len 就是按码点数
    if length > DESC_MAX:
        diags.append(Diagnostic(rel, "DESCRIPTION_TOO_LONG", f"{field_name} 有 {length} 个字符，上限 {DESC_MAX}"))
    elif length < DESC_SOFT_MIN:
        diags.append(Diagnostic(rel, "DESCRIPTION_SHORT",
                                f"{field_name} 只有 {length} 个字符，大概没写出触发条件", level="warning"))
    return text


def check_visibility(meta: dict[str, Any], rel: str, diags: list[Diagnostic]) -> None:
    value = meta.get("defaultVisibility")
    if value is not None and value not in VISIBILITIES:
        diags.append(Diagnostic(rel, "VISIBILITY_INVALID", f"defaultVisibility 只能是 {' / '.join(VISIBILITIES)}"))


def check_links(body: str, body_line: int, file_path: Path, root: Path, diags: list[Diagnostic],
                skill_dir: Path | None = None, package_dir: Path | None = None) -> None:
    """相对链接要存在（error）；跨出本 Skill 目录或指到别的包的 ../ 链接给 warning。

    投影后宿主读的是 .agents/skills/ 下的副本，Skill 里跨出本目录的 ../ 会指错。
    """
    rel = relpath(file_path, root)
    in_fence = False
    for offset, line in enumerate(body.splitlines()):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for target in LINK_RE.findall(line):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                continue
            clean = target.split("#", 1)[0]
            if not clean:
                continue
            destination = (file_path.parent / clean).resolve()
            lineno = body_line + offset
            if not destination.exists():
                diags.append(Diagnostic(rel, "BROKEN_LINK", f"相对链接指向的文件不存在：{target}", line=lineno))
                continue
            if not clean.startswith("../") and "/../" not in clean:
                continue
            if skill_dir is not None and not _inside(destination, skill_dir.resolve()):
                diags.append(Diagnostic(rel, "CROSS_PATH", "这个 ../ 跨出了本 Skill 目录，投影后会指错；"
                                        f"指别的 Skill 写名字，指文件写从仓库根出发的路径：{relpath(destination, root)}",
                                        level="warning", line=lineno))
            elif package_dir is not None and _inside(destination, (root / "packages").resolve()) \
                    and not _inside(destination, package_dir.resolve()):
                diags.append(Diagnostic(rel, "CROSS_PATH", "这个 ../ 指到了别的包，一挪就断；"
                                        f"写从仓库根出发的路径：{relpath(destination, root)}",
                                        level="warning", line=lineno))


def _inside(path: Path, directory: Path) -> bool:
    try:
        path.relative_to(directory)
        return True
    except ValueError:
        return False


def _check_body(body: str, body_line: int, path: Path, root: Path, diags: list[Diagnostic], **link_scope: Any) -> None:
    rel = relpath(path, root)
    if not body.strip():
        diags.append(Diagnostic(rel, "EMPTY_BODY", "正文为空"))
        return
    count = len(body.splitlines())
    if count > BODY_SOFT_LIMIT:
        diags.append(Diagnostic(rel, "BODY_TOO_LONG",
                                f"正文 {count} 行，超过 {BODY_SOFT_LIMIT} 行；细节拆到 references/ 按需读",
                                level="warning"))
    check_links(body, body_line, path, root, diags, **link_scope)


def _has_error(diags: list[Diagnostic], start: int) -> bool:
    return any(d.level == "error" for d in diags[start:])


# ---------------------------------------------------------------- 各类物料

def check_skill(skill_dir: Path, root: Path, tags: Tags, package: str | None = None,
                package_dir: Path | None = None) -> tuple[Material | None, list[Diagnostic]]:
    diags: list[Diagnostic] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return None, [Diagnostic(relpath(skill_dir, root), "SKILL_MD_MISSING", "Skill 目录里没有 SKILL.md")]
    loaded = _load(skill_md, root, diags)
    if loaded is None:
        return None, diags
    meta, body, body_line = loaded
    rel = relpath(skill_md, root)
    name = meta.get("name")
    if not isinstance(name, str) or not name:
        diags.append(Diagnostic(rel, "NAME_MISSING", "name 必填"))
        name = skill_dir.name
    elif not NAME_RE.match(name):
        diags.append(Diagnostic(rel, "NAME_INVALID", f"name 只能用小写字母、数字和单个连字符：{name}"))
    elif name != skill_dir.name:
        diags.append(Diagnostic(rel, "NAME_DIR_MISMATCH", f"name 是 {name}，目录名是 {skill_dir.name}，要一致"))
    description = check_description(meta.get("description"), rel, diags)
    check_metadata(meta, rel, tags, diags)
    check_visibility(meta, rel, diags)
    invocation = meta.get("disable-model-invocation")
    if invocation is not None and not isinstance(invocation, bool):
        diags.append(Diagnostic(rel, "INVOCATION_INVALID", "disable-model-invocation 只能是 true 或 false"))
    if invocation is True and not (skill_dir / "agents" / "openai.yaml").is_file():
        diags.append(Diagnostic(rel, "CODEX_POLICY_MISSING",
                                "只许手动调用的 Skill，Codex 还要 agents/openai.yaml 写 "
                                "policy.allow_implicit_invocation: false", level="warning"))
    _check_body(body, body_line, skill_md, root, diags, skill_dir=skill_dir, package_dir=package_dir)
    size = skill_md.stat().st_size
    if size > SKILL_BYTES_SOFT_LIMIT:
        diags.append(Diagnostic(rel, "SKILL_TOO_LARGE",
                                f"SKILL.md 有 {size} 字节，超过 {SKILL_BYTES_SOFT_LIMIT}；部分宿主会截断或拒载，"
                                "细节拆到 references/", level="warning"))
    material = Material("skill", package, str(name), rel, description, meta, body, [rel],
                        valid=not _has_error(diags, 0), body_line=body_line)
    return material, diags


def check_rule(path: Path, root: Path, tags: Tags, package: str | None = None,
               package_dir: Path | None = None) -> tuple[Material | None, list[Diagnostic]]:
    diags: list[Diagnostic] = []
    loaded = _load(path, root, diags)
    if loaded is None:
        return None, diags
    meta, body, body_line = loaded
    rel = relpath(path, root)
    rule_id = meta.get("id")
    if not isinstance(rule_id, str) or not NAME_RE.match(rule_id):
        diags.append(Diagnostic(rel, "RULE_ID_INVALID", "id 必填，用小写字母、数字和连字符"))
        rule_id = path.stem
    if meta.get("level") not in RULE_LEVELS:
        diags.append(Diagnostic(rel, "RULE_LEVEL_INVALID", f"level 只能是 must 或 should，现在是 {meta.get('level')!r}"))
    description = check_description(meta.get("description"), rel, diags)
    check_metadata(meta, rel, tags, diags)
    check_visibility(meta, rel, diags)
    when = meta.get("when")
    if when is not None and (not isinstance(when, dict) or
                             not all(isinstance(v, list) and v for v in when.values())):
        diags.append(Diagnostic(rel, "RULE_WHEN_INVALID", "when 要写成 键: [取值, ...] 的映射"))
    for key in ("phases", "requires", "verification"):
        value = meta.get(key)
        if value is not None and not (isinstance(value, list) and all(isinstance(v, str) for v in value)):
            diags.append(Diagnostic(rel, "RULE_FIELD_INVALID", f"{key} 要写成字符串列表"))
    check_rule_selection(meta, rel, diags)
    _check_body(body, body_line, path, root, diags, package_dir=package_dir)
    return Material("rule", package, str(rule_id), rel, description, meta, body, [rel],
                    valid=not _has_error(diags, 0), body_line=body_line), diags


def check_rule_selection(meta: dict[str, Any], rel: str, diags: list[Diagnostic]) -> None:
    """Rule 能不能被 `wskill rules` 选中、选中后能不能提示要验什么。拼错的字段会被静默忽略，所以要报出来。"""
    unknown = [key for key in meta if key not in RULE_KEYS]
    if unknown:
        diags.append(Diagnostic(rel, "RULE_FIELD_UNKNOWN",
                                f"头部有不认识的字段 {unknown}：拼错的字段会被静默忽略，认识的是 {list(RULE_KEYS)}",
                                level="warning"))
    when = meta.get("when")
    if isinstance(when, dict):
        bad = [key for key in when if key not in WHEN_KEYS]
        if bad:
            diags.append(Diagnostic(rel, "RULE_WHEN_KEY_UNKNOWN",
                                    f"when 的维度 {bad} 不在 {list(WHEN_KEYS)} 里：任务画像永远不会有这个维度，"
                                    "规则会一直停在 unresolved"))
        for key, values in when.items():
            listed = values if isinstance(values, list) else [values]
            for placeholder, level, why in (
                    ("any", "error", "画像里不会出现 any，这条规则永远选不中；不限这一维就把这个维度删掉"),
                    ("none", "error", "画像里的 none 会被换成空列表，这一项永远不命中；不限就删掉这个维度")):
                if placeholder in listed:
                    diags.append(Diagnostic(rel, "RULE_WHEN_PLACEHOLDER",
                                            f"when.{key} 写了 {placeholder}：`wskill rules` 按字面匹配，{why}",
                                            level=level))
    always = meta.get("always")
    if always is not None and not isinstance(always, bool):
        diags.append(Diagnostic(rel, "RULE_FIELD_INVALID", "always 只能写 true 或 false"))
    if meta.get("level") == "must" and not meta.get("verification"):
        diags.append(Diagnostic(rel, "RULE_VERIFICATION_MISSING",
                                "must 级 Rule 没写 verification：被选中时不会提示 verify 阶段要逐项给哪些证据",
                                level="warning"))


def check_lesson_body(body: str, body_line: int, rel: str, diags: list[Diagnostic]) -> None:
    """正文四节齐全、按顺序、不为空；不留模板占位；「怎么用」不写只有态度的空话。"""
    lines = body.splitlines()
    heads: list[tuple[str, int]] = []
    in_fence = False
    for index, line in enumerate(lines):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.startswith("## "):
            heads.append((line[3:].strip(), index))
    names = [name for name, _ in heads]
    problems = [f"缺「{s}」" for s in LESSON_SECTIONS if s not in names]
    present = [names.index(s) for s in LESSON_SECTIONS if s in names]
    if present != sorted(present):
        problems.append("顺序不对")
    sections: dict[str, tuple[int, list[str]]] = {}
    for position, (name, index) in enumerate(heads):
        end = heads[position + 1][1] if position + 1 < len(heads) else len(lines)
        sections.setdefault(name, (index, lines[index + 1:end]))
    for name in LESSON_SECTIONS:
        if name in sections and not any(re.sub(r"^\s*(?:[-*]|\d+\.)\s*", "", l).strip() for l in sections[name][1]):
            problems.append(f"「{name}」为空")
    if problems:
        diags.append(Diagnostic(rel, "LESSON_SECTIONS",
                                "正文按 背景 / 要点 / 证据 / 怎么用 四节写：" + "、".join(problems), line=body_line))
    for index, line in enumerate(lines):
        hit = next((p for p in LESSON_PLACEHOLDERS if p in line), None)
        if hit:
            diags.append(Diagnostic(rel, "LESSON_PLACEHOLDER", f"还留着模板占位「{hit}」：填完再提交",
                                    line=body_line + index))
            break
    if "怎么用" in sections:
        start, content = sections["怎么用"]
        for offset, line in enumerate(content, start=1):
            if VAGUE_ADVICE_RE.search(line):
                diags.append(Diagnostic(rel, "LESSON_VAGUE_ADVICE",
                                        "「怎么用」这一条只表达态度（要注意、要重视……），改成能执行的动作或检查项",
                                        level="warning", line=body_line + start + offset))


def check_doc(entry: Path, root: Path, tags: Tags, key: str, members: list[Path], package: str | None = None,
              package_dir: Path | None = None) -> tuple[Material | None, list[Diagnostic]]:
    diags: list[Diagnostic] = []
    loaded = _load(entry, root, diags)
    if loaded is None:
        return None, diags
    meta, body, body_line = loaded
    rel = relpath(entry, root)
    description = check_description(meta.get("description"), rel, diags)
    check_metadata(meta, rel, tags, diags)
    check_visibility(meta, rel, diags)
    _check_body(body, body_line, entry, root, diags, package_dir=package_dir)
    for member in members:
        text = member.read_text(encoding="utf-8", errors="replace")
        try:
            _, member_body, member_line = frontmatter.split(text)
        except frontmatter.FrontmatterError as error:
            diags.append(Diagnostic(relpath(member, root), "BAD_FRONTMATTER", str(error), line=error.line))
            continue
        check_links(member_body, member_line, member, root, diags, package_dir=package_dir)
    files = [rel] + [relpath(m, root) for m in members]
    return Material("doc", package, key, rel, description, meta, body, files,
                    valid=not _has_error(diags, 0), body_line=body_line), diags


def check_lesson(path: Path, root: Path) -> tuple[Material | None, list[Diagnostic]]:
    diags: list[Diagnostic] = []
    loaded = _load(path, root, diags)
    if loaded is None:
        return None, diags
    meta, body, body_line = loaded
    rel = relpath(path, root)
    lesson_id = meta.get("id")
    if not isinstance(lesson_id, str) or not lesson_id:
        diags.append(Diagnostic(rel, "LESSON_ID_MISSING", "id 必填"))
        lesson_id = path.stem
    title = meta.get("title")
    if not isinstance(title, str) or not title.strip():
        diags.append(Diagnostic(rel, "LESSON_TITLE_MISSING", "title 必填"))
        title = ""
    date = meta.get("date")
    if not isinstance(date, str) or not DATE_RE.match(date):
        diags.append(Diagnostic(rel, "LESSON_DATE_INVALID", "date 必填，格式 YYYY-MM-DD"))
    if meta.get("kind") not in LESSON_KINDS:
        diags.append(Diagnostic(rel, "LESSON_KIND_INVALID", f"kind 只能是 {' / '.join(LESSON_KINDS)}"))
    if not isinstance(meta.get("tags"), list) or not meta.get("tags"):
        diags.append(Diagnostic(rel, "LESSON_TAGS_MISSING", "tags 至少写一个，便于搜索", level="warning"))
    check_lesson_body(body, body_line, rel, diags)
    _check_body(body, body_line, path, root, diags)
    return Material("lesson", None, str(lesson_id), rel, str(title), meta, body, [rel],
                    valid=not _has_error(diags, 0), body_line=body_line), diags


def check_preferences(path: Path, root: Path) -> tuple[dict[str, dict[str, Any]], list[Diagnostic]]:
    """偏好只支持 boolean 和 enum；enum 每个选项都要写含义，default 必须是选项之一。"""
    rel = relpath(path, root)
    diags: list[Diagnostic] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {}, [Diagnostic(rel, "PREFERENCES_INVALID", f"读不出来：{error}")]
    if not isinstance(data, dict):
        return {}, [Diagnostic(rel, "PREFERENCES_INVALID", "顶层要是对象")]
    valid: dict[str, dict[str, Any]] = {}
    for name, decl in data.items():
        where = f"{rel}#{name}"
        if not PREF_NAME_RE.match(name):
            diags.append(Diagnostic(where, "PREF_NAME", "偏好名形如 group.name（小写开头，至少一个点）"))
            continue
        if not isinstance(decl, dict) or not str(decl.get("description", "")).strip():
            diags.append(Diagnostic(where, "PREF_DESCRIPTION", "每个偏好都要写 description"))
            continue
        kind = decl.get("type")
        if kind == "boolean":
            if not isinstance(decl.get("default"), bool) or set(decl) - {"type", "default", "description"}:
                diags.append(Diagnostic(where, "PREF_BOOLEAN", "boolean 偏好只有 type、default（true/false）、description"))
                continue
        elif kind == "enum":
            options = decl.get("options")
            if not isinstance(options, dict) or len(options) < 2 or \
                    not all(isinstance(v, str) and v.strip() for v in options.values()):
                diags.append(Diagnostic(where, "PREF_ENUM", "enum 至少两个选项，每个选项都写含义"))
                continue
            if decl.get("default") not in options:
                diags.append(Diagnostic(where, "PREF_ENUM_DEFAULT", "enum 的 default 必须是选项之一"))
                continue
            if set(decl) - {"type", "default", "description", "options"}:
                diags.append(Diagnostic(where, "PREF_ENUM", "enum 偏好只有 type、default、description、options"))
                continue
        else:
            diags.append(Diagnostic(where, "PREF_TYPE", "type 只能是 boolean 或 enum"))
            continue
        valid[name] = decl
    return valid, diags


# ---------------------------------------------------------------- 包

@dataclass
class Package:
    id: str
    path: str
    name: str = ""
    description: str = ""
    maintainers: list[str] = field(default_factory=list)
    preferences: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "description": self.description, "path": self.path}


def _markdown_files(directory: Path) -> list[Path]:
    files = []
    for current, dirs, names in os.walk(directory, followlinks=True):
        dirs[:] = sorted(d for d in dirs if not d.startswith((".", "_")) and d != "node_modules")
        for name in sorted(names):
            if name.endswith(".md") and not name.startswith((".", "_")):
                files.append(Path(current) / name)
    return files


def scan_package(root: Path, pkg_dir: Path, tags: Tags) -> tuple[Package | None, list[Material], list[Diagnostic]]:
    pkg_id = pkg_dir.name
    rel_pkg = relpath(pkg_dir, root)
    diags: list[Diagnostic] = []
    materials: list[Material] = []
    if not NAME_RE.match(pkg_id):
        return None, [], [Diagnostic(rel_pkg, "PACKAGE_ID", "包目录名只能用小写字母、数字和连字符")]
    info_path = pkg_dir / "package-info.json"
    package = Package(pkg_id, rel_pkg)
    if not info_path.is_file():
        diags.append(Diagnostic(rel_pkg, "PACKAGE_INFO_MISSING", "包里必须有 package-info.json（name、description）"))
        return None, [], diags
    try:
        info = json.loads(info_path.read_text(encoding="utf-8"))
        if not isinstance(info, dict):
            raise ValueError("顶层要是对象")
    except (OSError, ValueError) as error:
        return None, [], [Diagnostic(relpath(info_path, root), "PACKAGE_INFO_INVALID", f"读不出来：{error}")]
    info_rel = relpath(info_path, root)
    if not isinstance(info.get("name"), str) or not info["name"].strip():
        diags.append(Diagnostic(info_rel, "PACKAGE_NAME", "name（显示名）必填"))
    package.name = str(info.get("name", pkg_id))
    package.description = check_description(info.get("description"), info_rel, diags)
    maintainers = info.get("maintainers", [])
    if not isinstance(maintainers, list) or not all(isinstance(m, str) for m in maintainers):
        diags.append(Diagnostic(info_rel, "PACKAGE_MAINTAINERS", "maintainers 要写成字符串列表"))
    else:
        package.maintainers = maintainers
    extra = sorted(set(info) - {"name", "description", "maintainers"})
    if extra:
        diags.append(Diagnostic(info_rel, "PACKAGE_INFO_FIELD", f"package-info.json 有多余字段：{', '.join(extra)}"))

    prefs_path = pkg_dir / "preferences.json"
    if prefs_path.is_file():
        package.preferences, found = check_preferences(prefs_path, root)
        diags.extend(found)

    agents_md = pkg_dir / "AGENTS.md"
    if agents_md.is_file():
        text = agents_md.read_text(encoding="utf-8")
        materials.append(Material("agents-md", pkg_id, "AGENTS", relpath(agents_md, root),
                                  package.description, {}, text, [relpath(agents_md, root)]))
        if len(text.splitlines()) > 60:
            diags.append(Diagnostic(relpath(agents_md, root), "AGENTS_MD_LONG",
                                    "包说明会进每个装了这个包的会话，超过 60 行了，细节挪进 Skill 或 Doc",
                                    level="warning"))

    skills_dir = pkg_dir / "skills"
    if skills_dir.is_dir():
        for child in sorted(skills_dir.iterdir()):
            if child.name.startswith((".", "_")) or not child.is_dir():
                continue
            material, found = check_skill(child, root, tags, pkg_id, pkg_dir)
            diags.extend(found)
            if material:
                materials.append(material)

    rules_dir = pkg_dir / "rules"
    if rules_dir.is_dir():
        for path in _markdown_files(rules_dir):
            if path.name in NAVIGATION:
                continue
            material, found = check_rule(path, root, tags, pkg_id, pkg_dir)
            diags.extend(found)
            if material:
                materials.append(material)

    docs_dir = pkg_dir / "docs"
    if docs_dir.is_dir():
        bundles = sorted({p.parent for p in _markdown_files(docs_dir) if p.name == "index.md"})
        claimed: set[Path] = set()
        for bundle in bundles:
            if any(_inside(bundle, other) and bundle != other for other in bundles):
                continue
            members = [p for p in _markdown_files(bundle) if p.name != "index.md" or p.parent != bundle]
            members = [p for p in members if p.name not in NAVIGATION]
            claimed.update(members)
            claimed.add(bundle / "index.md")
            key = relpath(bundle, docs_dir)
            material, found = check_doc(bundle / "index.md", root, tags, key, members, pkg_id, pkg_dir)
            diags.extend(found)
            if material:
                materials.append(material)
        for path in _markdown_files(docs_dir):
            if path in claimed or path.name in NAVIGATION:
                continue
            key = relpath(path, docs_dir)[:-3]
            material, found = check_doc(path, root, tags, key, [], pkg_id, pkg_dir)
            diags.extend(found)
            if material:
                materials.append(material)
    return package, materials, diags


@dataclass
class Library:
    root: Path
    tags: Tags
    packages: dict[str, Package]
    materials: list[Material]
    diagnostics: list[Diagnostic]
    vocab: Any = None  # 画像受控词表（wskill.vocab.Vocabulary）
    signals: Any = None  # diff → 画像的信号表（wskill.signals.SignalTable）

    def find(self, kind: str, package: str, key: str) -> Material | None:
        for item in self.materials:
            if item.kind == kind and item.package == package and item.key == key:
                return item
        return None

    def packaged(self) -> list[Material]:
        return [m for m in self.materials if m.package is not None]


def load_library(root: Path, include_lessons: bool = True) -> Library:
    root = root.resolve()
    tags, diags = Tags.load(root)
    packages: dict[str, Package] = {}
    materials: list[Material] = []
    packages_dir = root / "packages"
    if packages_dir.is_dir():
        for child in sorted(packages_dir.iterdir()):
            if child.name.startswith((".", "_")) or not child.is_dir():
                continue
            package, found_materials, found = scan_package(root, child, tags)
            diags.extend(found)
            if package:
                packages[package.id] = package
                materials.extend(found_materials)

    lessons_dir = root / "notes" / "lessons"
    if include_lessons and lessons_dir.is_dir():
        for path in sorted(lessons_dir.glob("*.md")):
            if path.name in NAVIGATION or path.name.startswith(("_", ".")):
                continue
            material, found = check_lesson(path, root)
            diags.extend(found)
            if material:
                materials.append(material)

    check_references(materials, diags)
    check_rule_reachability(materials, diags)
    from wskill.vocab import Vocabulary  # 局部导入，避免循环依赖

    vocab, vocab_diags = Vocabulary.load(root)
    diags.extend(vocab_diags)
    for item in materials:
        if item.kind == "rule" and isinstance(item.meta.get("when"), dict):
            vocab.check_when(item.meta["when"], item.path, diags)
    from wskill.signals import SignalTable

    signals, signal_diags = SignalTable.load(root)
    diags.extend(signal_diags)
    diags.extend(signals.check_operations(vocab))
    seen: dict[tuple[str, str], str] = {}
    for item in materials:
        if item.kind not in ("skill", "rule", "lesson"):
            continue
        identity = (item.kind, item.key)
        if identity in seen:
            code = {"skill": "SKILL_NAME_DUP", "rule": "RULE_ID_DUP", "lesson": "LESSON_ID_DUP"}[item.kind]
            diags.append(Diagnostic(item.path, code, f"{item.kind} {item.key} 和 {seen[identity]} 重名，全局要唯一"))
        else:
            seen[identity] = item.path
    return Library(root, tags, packages, materials, diags, vocab, signals)


def check_references(materials: list[Material], diags: list[Diagnostic]) -> None:
    """正文提到的经验卡、Rule、Skill 必须存在：合并或删除物料后，引用要一起改，否则就是断链（error）。"""
    known = {"lesson": {m.key for m in materials if m.kind == "lesson"},
             "Rule": {m.key for m in materials if m.kind == "rule"},
             "Skill": {m.key for m in materials if m.kind == "skill"}}
    for item in materials:
        if not item.body:
            continue
        in_fence = False
        for lineno, line in enumerate(item.body.splitlines(), start=item.body_line):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for traced in LESSON_TRACE_RE.findall(line):
                if traced[2:] in known["lesson"]:
                    diags.append(Diagnostic(item.path, "MERGED_CARD_PRESENT",
                                            f"写着「由{traced}并入」，但经验卡 {traced[2:]} 还在：合并后要删卡，"
                                            "否则同一内容两处并存", line=lineno))
            text = LESSON_TRACE_RE.sub("", line)
            for ref in LESSON_REF_RE.findall(text):
                if ref not in known["lesson"]:
                    diags.append(Diagnostic(item.path, "DANGLING_REF",
                                            f"提到的经验卡 {ref} 不存在；合并或删除后要改指向新位置", line=lineno))
            for kind, name in NAMED_REF_RE.findall(text):
                if name not in known[kind]:
                    diags.append(Diagnostic(item.path, "DANGLING_REF",
                                            f"提到的 {kind} `{name}` 不存在", line=lineno))
        absorbed = sorted({card for group in MERGE_MARK_RE.findall(item.body)
                           for card in re.findall(r"L\d{4,}", group)})
        if len(absorbed) >= MERGE_TARGET_LIMIT:
            diags.append(Diagnostic(item.path, "MERGE_TARGET_HEAVY",
                                    f"已标记吸收 {len(absorbed)} 张卡（{'、'.join(absorbed)}）：回看独有信息是否都在、"
                                    "读起来是否仍聚焦；臃肿就拆回，不要继续往里并", level="warning"))


def check_rule_reachability(materials: list[Material], diags: list[Diagnostic]) -> None:
    """`wskill rules` 只按 always、when 和别的规则的 requires 选规则；三者都没有的规则永远选不中，只能被搜到。"""
    rules = [m for m in materials if m.kind == "rule"]
    required_by = {rid for m in rules for rid in (m.meta.get("requires") or []) if isinstance(rid, str)}
    for rule in rules:
        when = rule.meta.get("when")
        if rule.meta.get("always") is True or (isinstance(when, dict) and when) or rule.key in required_by:
            continue
        must = rule.level == "must"
        diags.append(Diagnostic(rule.path, "RULE_NEVER_SELECTED",
                                "没有 when、没有 always: true，也没有别的规则 requires 它：`wskill rules` 永远不会选中，"
                                "只能被搜到" + ("；must 级规则必须能被选中" if must else ""),
                                level="error" if must else "warning"))


def search(materials: list[Material], words: list[str], tag_filters: dict[str, list[str]] | None = None) -> list[Material]:
    """多个词同时命中 key、description、tags；标签同维任一命中、不同维都要满足；any 视为命中。"""
    lowered = [w.lower() for w in words if w.strip()]
    hits = []
    for item in materials:
        tags_text = " ".join(map(str, item.meta.get("tags") or []))
        haystack = " ".join([item.key, item.description, item.package or "", tags_text]).lower()
        if not all(w in haystack for w in lowered):
            continue
        if tag_filters:
            metadata = item.meta.get("metadata") if isinstance(item.meta.get("metadata"), dict) else None
            if metadata is None:
                continue
            ok = True
            for dim, wanted in tag_filters.items():
                values = metadata.get(dim) or []
                if "any" in values and "any" not in wanted:
                    continue
                if not set(values) & set(wanted):
                    ok = False
                    break
            if not ok:
                continue
        hits.append(item)
    return hits
