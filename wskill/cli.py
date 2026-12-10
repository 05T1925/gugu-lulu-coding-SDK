"""wskill 命令行入口。所有子命令都支持 --json，输出一行结构化结果；退出码 0 表示 ok。

物料与安装（包模型，见 docs/harness-model.md）::

    wskill check [路径...]                检查包、物料、偏好、经验卡片（error 拦，warning 只提示）
    wskill list [--all] [--kind skill]    列出物料与选择状态
    wskill search 词... [--tag 维=值]      搜物料（多词同时命中；同维任一、不同维都要满足）
    wskill tags [维度] [值]                查标签词表
    wskill apply [--if-changed|--check] [--target 目录]   按选择投影 .agents/skills 和 *.gen.md
    wskill config get | set               看/改选择（set 从 stdin 读 {"harness": ...}，整体替换个人层）
    wskill pref list | get 名 | set 名 值  偏好
    wskill scene list | apply 标识 [--yes|--dry-run] | save 标识 --name 名 | delete 标识

开发纪律::

    wskill rules [--profile 文件|-]        按任务画像选出必须读的 Rule
    wskill scan --staged|--worktree|--since REF|--all|--push   敏感信息与大文件扫描（--push 供 pre-push hook）
    wskill scan-compare --old A --new B [--legacy-old]     新旧规则集对拍：新增命中必须为空
    wskill gate [--base REF] [--all] [--only 名] [--dry-run] [--fresh]   按改动路径跑验证门禁；--fresh 只看证据是否覆盖当前代码
    wskill init [目录] [--apply] [--no-hooks] [--claude]   给项目铺 Agent 工作台骨架
    wskill install [--host claude,codex] [--bin] [--apply] [--uninstall]   把投影的 Skill 装到各宿主

留痕::

    wskill delivery list|create|update|show|close         交付记录
    wskill flow start|status|advance 名字 [--workflow W] [--approved-by 人]   阶段状态机（人工门禁阶段要放行人）
    wskill decide 名字 < decision.json / wskill decisions 名字   决策账本
    wskill lesson new|list|churn [--worktree] [--record]   经验卡片；churn 统计每轮删卡数与存量审计停止条件
    wskill fingerprint < plan.json / wskill redact < data  计划指纹、脱敏
    wskill claims [台账.json]          核对证据声明：层级（事实/意图/发现）、归属（本人/他人/外部参考）、独立性
    wskill run-result <结果.json> [--markdown-out 文件]  校验 loom 运行结果并生成任务交付摘要
    wskill project-context <项目根> [--output 文件]   只读发现项目上下文与任务契约，不执行项目脚本
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from wskill import (__version__, claims, config, delivery, evidence, flow, gate, infer, init, install, lessons,
                    materials, projection, projectcontext, records, rules, runresult, scan)
from wskill.common import Diagnostic, Report, emit, find_root, package_root, relpath

ROOT_MARKERS = (".wskill", "packages", ".git")


def _read_stdin_json(required: bool = False) -> dict[str, Any]:
    raw = sys.stdin.read()
    if not raw.strip():
        if required:
            raise SystemExit("stdin 需要一个 JSON 对象")
        return {}
    try:
        data = json.loads(raw)
    except ValueError as error:
        raise SystemExit(f"stdin 不是合法 JSON：{error}")
    if not isinstance(data, dict):
        raise SystemExit("stdin 需要一个 JSON 对象")
    return data


def _root(args: argparse.Namespace, markers: Sequence[str] = ROOT_MARKERS) -> Path:
    return find_root(args.root, markers) if getattr(args, "root", None) else find_root(markers=markers)


def _library(args: argparse.Namespace) -> materials.Library:
    return materials.load_library(_root(args))


def _fail(command: str, code: str, message: str, as_json: bool, exit_code: int = 1) -> int:
    emit({"ok": False, "command": command, "error": {"code": code, "message": message}}, as_json,
         [f"{code}: {message}"])
    return exit_code


# ---------------------------------------------------------------- check / list / search / tags

def cmd_check(args: argparse.Namespace) -> int:
    library = _library(args)
    report = Report("check")
    diags = library.diagnostics
    if args.paths:
        wanted = [Path(p).resolve() for p in args.paths]
        diags = [d for d in diags if any(str((library.root / d.path.split("#")[0]).resolve()).startswith(str(w))
                                         for w in wanted)]
    report.extend(diags)
    _, config_diags = config.effective(library, personal={})
    report.extend(d for d in config_diags if d.path == config.DEFAULT_FILE)
    report.data["checked"] = len(library.materials)
    report.data["packages"] = len(library.packages)
    payload = report.to_dict()
    lines = [item.render() for item in report.diagnostics]
    lines.append(f"检查 {payload['packages']} 个包、{payload['checked']} 份物料："
                 f"{payload['errors']} 个错误，{payload['warnings']} 个提示")
    emit(payload, args.json, lines)
    return 0 if report.ok else 1


def cmd_list(args: argparse.Namespace) -> int:
    library = _library(args)
    rows, diags = config.effective(library)
    lessons_rows = [m.to_dict() for m in library.materials if m.kind == "lesson"]
    if not args.all:
        rows = [r for r in rows if r["include"]]
    if args.kind:
        rows = [r for r in rows if r["kind"] == args.kind]
    payload = {"ok": True, "command": "list", "scene": config.current_scene(library), "items": rows,
               "lessons": len(lessons_rows), "diagnostics": [d.to_dict() for d in diags]}
    mark = {"visible": "●", "searchable": "○", "hidden": "·"}
    lines = [f"场景：{payload['scene']}"]
    for row in rows:
        state = mark.get(row["visibility"], "?") if row["include"] else "✗"
        lines.append(f"{state} {row['kind']:<9} {row['package']}/{row['key']:<28} {row['description'][:50]}")
    lines.append("● visible  ○ searchable  · hidden  ✗ 未选中" + ("" if args.all else "（加 --all 看未选中的）"))
    lines += [d.render() for d in diags]
    emit(payload, args.json, lines)
    return 0


def _tag_filters(values: list[str] | None) -> dict[str, list[str]]:
    filters: dict[str, list[str]] = {}
    for item in values or []:
        dim, _, value = item.partition("=")
        if not dim or not value:
            raise SystemExit(f"--tag 要写成 维度=值：{item}")
        filters.setdefault(dim, []).append(value)
    return filters


def cmd_search(args: argparse.Namespace) -> int:
    library = _library(args)
    rows, _ = config.effective(library)
    included = {(r["kind"], r["package"], r["key"]) for r in rows if r["include"]}
    pool = [m for m in library.materials
            if m.kind == "lesson" or args.ignore_include or (m.kind, m.package, m.key) in included]
    hits = materials.search(pool, args.words, _tag_filters(args.tag))
    payload = {"ok": True, "command": "search", "items": [m.to_dict() for m in hits]}
    lines = [f"{m.kind:<9} {(m.package or '-') + '/' + m.key:<36} {m.path}" for m in hits]
    if not lines:
        lines = [f"没找到：{' '.join(args.words) or args.tag}" +
                 ("" if args.ignore_include else "；要扩大到未选中的物料加 --ignore-include")]
    emit(payload, args.json, lines)
    return 0


def cmd_tags(args: argparse.Namespace) -> int:
    root = _root(args)
    path = root / "spec" / "tags.json"
    if not path.is_file():
        return _fail("tags", "TAGS_MISSING", "没有 spec/tags.json", args.json)
    data = json.loads(path.read_text(encoding="utf-8"))
    dims = data["dimensions"]
    if args.dimension and args.dimension not in dims:
        return _fail("tags", "TAG_UNKNOWN", f"没有维度 {args.dimension}；可选：{', '.join(dims)}", args.json)
    if args.value:
        spec = dims[args.dimension]["values"].get(args.value)
        if spec is None:
            return _fail("tags", "TAG_UNKNOWN", f"{args.dimension} 没有值 {args.value}", args.json)
        emit({"ok": True, "command": "tags", "dimension": args.dimension, "value": args.value, **spec}, args.json,
             [f"{args.dimension}={args.value}：{spec['title']}", f"  什么时候打：{spec['when']}"])
        return 0
    if args.dimension:
        values = dims[args.dimension]["values"]
        emit({"ok": True, "command": "tags", "dimension": args.dimension, "values": values}, args.json,
             [f"{args.dimension}（{dims[args.dimension]['title']}）"] +
             [f"  {k:<14} {v['title']}" for k, v in values.items()])
        return 0
    emit({"ok": True, "command": "tags", "rules": data.get("rules"),
          "dimensions": {k: v["title"] for k, v in dims.items()}}, args.json,
         [f"{k:<10} {v['title']}（{len(v['values'])} 个值）" for k, v in dims.items()] +
         ["", *[f"- {v}" for v in (data.get("rules") or {}).values()]])
    return 0


# ---------------------------------------------------------------- apply / config / pref / scene

def _apply(library: materials.Library, target: Path, mode: str) -> dict[str, Any]:
    rows, diags = config.effective(library)
    try:
        personal = config.read_personal()
        default = config.read_default(library.root)
    except config.ConfigError as error:
        return {"ok": False, "command": "apply", "error": {"code": error.code, "message": str(error)}}
    zero = personal.get("scene") == "zero"
    stamp = projection.fingerprint(library.root, rows, zero,
                                   [default.get("harness"), personal.get("harness"), str(library.root)])
    previous = projection.read_fingerprint(target)
    if mode in ("check", "if-changed"):
        state = "synced" if previous.get("fingerprint") == stamp and not previous.get("failed") else "pending"
        if mode == "check" or state == "synced":
            return {"ok": True, "command": "apply", "state": state, "checkedAt": previous.get("at"),
                    "diagnostics": [d.to_dict() for d in diags]}
    changes, project_diags = projection.project(library.root, target, rows, zero)
    diags = diags + project_diags
    failed = any(d.level == "error" for d in diags)
    from datetime import datetime, timezone
    projection.write_fingerprint(target, {
        "fingerprint": previous.get("fingerprint") if failed else stamp,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "failed": [d.to_dict() for d in diags if d.level == "error"] or None,
    })
    return {"ok": not failed, "command": "apply", "state": "failed" if failed else "synced", "zero": zero,
            "target": str(target), "projection": changes, "diagnostics": [d.to_dict() for d in diags]}


def cmd_apply(args: argparse.Namespace) -> int:
    library = _library(args)
    target = Path(args.target).resolve() if args.target else library.root
    mode = "check" if args.check else ("if-changed" if args.if_changed else "always")
    result = _apply(library, target, mode)
    lines = [f"投影：{result.get('state', 'error')}"]
    for key in ("created", "updated", "removed"):
        items = (result.get("projection") or {}).get(key) or []
        if items:
            lines.append(f"  {key}: {', '.join(items)}")
    lines += [f"  [{d['level']}] {d['path']} {d['code']}: {d['message']}" for d in result.get("diagnostics", [])]
    if result.get("error"):
        lines.append(f"{result['error']['code']}: {result['error']['message']}")
    emit(result, args.json, lines)
    return 0 if result["ok"] else 1


def cmd_config(args: argparse.Namespace) -> int:
    library = _library(args)
    if args.action == "get":
        try:
            personal = config.read_personal()
            default = config.read_default(library.root)
        except config.ConfigError as error:
            return _fail("config get", error.code, str(error), args.json)
        payload = {"ok": True, "command": "config get", "default": default, "personal": personal,
                   "personalPath": str(config.personal_path()), "scene": config.current_scene(library, personal)}
        emit(payload, args.json, [json.dumps(payload, ensure_ascii=False, indent=2)])
        return 0
    data = _read_stdin_json(required=True)
    if "preferences" in data or set(data) - {"harness"}:
        return _fail("config set", "BAD_INPUT", "只接受 {\"harness\": ...}；偏好用 wskill pref set", args.json, 2)
    diags = config.validate_harness(data.get("harness"), "stdin")
    if diags:
        return _fail("config set", "INVALID_SELECTION", "; ".join(d.message for d in diags), args.json)
    personal = config.read_personal()
    personal.setdefault("version", 1)
    personal["harness"] = data["harness"]
    config.write_personal(personal)
    result = _apply(library, library.root, "always")
    result.update(command="config set", saved=True)
    emit(result, args.json, [f"已保存个人选择；投影：{result.get('state')}"])
    return 0 if result["ok"] else 1


def cmd_pref(args: argparse.Namespace) -> int:
    library = _library(args)
    try:
        if args.action == "list":
            items = config.pref_list(library)
            emit({"ok": True, "command": "pref list", "items": items}, args.json,
                 [f"{i['name']:<36} = {i['value']!s:<10} ({i['source']}) {i['description']}" for i in items]
                 or ["没有声明任何偏好"])
        elif args.action == "get":
            value = config.pref_get(library, args.name)
            emit({"ok": True, "command": "pref get", "name": args.name, "value": value}, args.json, [str(value)])
        else:
            value = config.pref_set(library, args.name, args.value)
            emit({"ok": True, "command": "pref set", "name": args.name, "value": value}, args.json,
                 [f"{args.name} = {value}"])
    except config.ConfigError as error:
        return _fail(f"pref {args.action}", error.code, str(error), args.json)
    return 0


def cmd_scene(args: argparse.Namespace) -> int:
    library = _library(args)
    try:
        personal = config.read_personal()
        if args.action == "list":
            current = config.current_scene(library, personal)
            scenes = [{"key": k, "name": v, "builtin": True} for k, v in config.BUILTIN_SCENES.items()]
            scenes += [{"key": k, "name": v["name"], "builtin": False} for k, v in (personal.get("scenes") or {}).items()]
            emit({"ok": True, "command": "scene list", "current": current, "scenes": scenes}, args.json,
                 [f"{'*' if s['key'] == current else ' '} {s['key']:<12} {s['name']}" for s in scenes] +
                 ([] if current != "custom" else ["（当前选择没存成场景：custom；切换前先 scene save）"]))
        elif args.action == "apply":
            target = config.scene_target(library, args.key, personal)
            changes = config.scene_diff(library, personal, target)
            unsaved = config.current_scene(library, personal) == "custom" and args.key != "zero"
            if args.dry_run or not args.yes:
                lines = [f"切到 {args.key} 会改变 {len(changes)} 项："] + \
                        [f"  {c['package'] or ''}/{c['key']} {c['from']} → {c['to']}" for c in changes]
                if unsaved:
                    lines.append("注意：当前选择没存成场景，切走会丢；先 wskill scene save <标识> --name <名>")
                lines.append("确认后加 --yes 执行")
                emit({"ok": not (not args.dry_run and not args.yes), "command": "scene apply", "key": args.key,
                      "changes": changes, "unsavedSelection": unsaved,
                      **({} if args.dry_run else {"error": {"code": "SCENE_CONFIRM_REQUIRED",
                                                            "message": "确认后加 --yes"}})}, args.json, lines)
                return 0 if args.dry_run else 1
            config.write_personal(target)
            result = _apply(library, library.root, "always")
            emit({**result, "command": "scene apply", "key": args.key, "changes": changes}, args.json,
                 [f"已切到 {args.key}（{len(changes)} 项变化）；投影：{result.get('state')}"])
            return 0 if result["ok"] else 1
        elif args.action == "save":
            scene = config.scene_save(library, args.key, args.name or args.key, args.force)
            emit({"ok": True, "command": "scene save", "key": args.key, "scene": scene}, args.json,
                 [f"已保存场景 {args.key}"])
        else:
            config.scene_delete(args.key)
            emit({"ok": True, "command": "scene delete", "key": args.key}, args.json, [f"已删除场景 {args.key}"])
    except config.ConfigError as error:
        return _fail(f"scene {args.action}", error.code, str(error), args.json)
    return 0


# ---------------------------------------------------------------- rules

def cmd_rules(args: argparse.Namespace) -> int:
    library = _library(args)
    vocab = library.vocab
    if args.vocab is not None:
        return _rules_vocab(vocab, args)
    if args.profile == "-":
        given = _read_stdin_json(required=True)
    elif args.profile:
        given = json.loads(Path(args.profile).read_text(encoding="utf-8"))
    else:
        given = {}
    profile, mapped, unknown_values = vocab.normalize(given)
    rows, _ = config.effective(library)
    pool = {(r["package"], r["key"]) for r in rows if r["include"] or args.ignore_include}
    everything = [m for m in library.materials if m.kind == "rule" and m.valid]
    candidates = [m for m in everything if (m.package, m.key) in pool]
    result = rules.select(candidates, profile)
    chosen = {r["id"] for r in result["required"]}
    # 没启用的包里也有命中的规则时默认列出来，让人自己决定要不要装那个包
    package_of = {m.key: m.package for m in everything}
    outside = [] if args.ignore_include else [
        {"id": r["id"], "level": r["level"], "path": r["path"], "package": package_of.get(r["id"], "")}
        for r in rules.select(everything, profile)["required"] if r["id"] not in chosen]
    near = rules.near_misses(everything, profile, chosen | {item["id"] for item in outside})
    report = Report("rules")
    for dim, values in unknown_values.items():
        for value in values:
            hint = vocab.suggest(dim, value)
            report.extend([Diagnostic("profile", "PROFILE_VALUE_UNKNOWN",
                                      f"画像 {dim} 的 {value} 不在词表里，不会命中任何规则"
                                      + (f"；是不是 {'、'.join(hint)}" if hint else "")
                                      + f"（wskill rules --vocab {dim} 看可选值）")])
    payload = {**report.to_dict(), "profile": profile, "given": given, "mapped": mapped, **result,
               "outsideSelection": outside, "nearMisses": near, "unknownProfileValues": unknown_values}
    lines = ["必须读（打开原文并遵守）："] + \
            [f"  [{r['level']}] {r['id']:<28} {r['path']}  ← {r['reason']}" for r in result["required"]]
    if outside:
        groups: dict[str, list[dict[str, Any]]] = {}
        for item in outside:
            groups.setdefault(item["package"], []).append(item)
        lines.append(f"本次命中，但所在包未启用：{len(outside)} 条（要用就启用该包，或这次加 --ignore-include）：")
        for package, items in groups.items():
            lines.append(f"  包 {package}：" + "、".join(f"{i['id']}[{i['level']}]" for i in items))
        lines.append('  启用：个人选择 ~/.wskill/personal.json 的 harness.packages 里加 {"<包>": {"include": true}}'
                     "（wskill config set 整份替换个人层）")
    if result["unresolved"]:
        lines.append("待定（画像缺维度，补全后重跑；不确定时按需要读处理）：")
        lines += [f"  {u['id']:<28} {u['reason']}" for u in result["unresolved"]]
    if result["verification"]:
        lines.append("verify 阶段要逐项给证据：" + "、".join(result["verification"]))
    for item in mapped:
        lines.append(f"画像 {item['dimension']} 的 {item['given']} 按别名换成了 {item['as'] or '空（无副作用）'}")
    lines.extend(_near_lines(vocab, near))
    lines.extend(item.render() for item in report.diagnostics)
    emit(payload, args.json, lines)
    return 0 if report.ok else 1


def _near_lines(vocab: Any, near: dict[str, list[str]]) -> list[str]:
    """只差 operations 的规则：规则名 + 它需要的动作 + 该动作在词表里的解释（全文，不截断）。"""
    if not near:
        return []
    lines = ["只差 operations 的规则（动作 + 词表解释；这次真碰到了就把动作加进画像，或用 wskill profile --diff 反推）："]
    for value, ids in list(near.items())[:10]:
        what = (vocab.values("operations").get(value) or {}).get("when", "（词表没有这个值）")
        lines.append(f"  {value}：{what}")
        lines.append(f"    加上后选中：{'、'.join(ids)}")
    if len(near) > 10:
        lines.append(f"  ……另有 {len(near) - 10} 个动作，--json 看全部")
    return lines


def _rule_library(repo: Path) -> materials.Library:
    """画像反推用在别人的仓库里：规则与词表读本仓（wentao-skill），目标仓没有 packages/ 时也一样。"""
    return materials.load_library(repo if (repo / "packages").is_dir() else package_root())


def _selected_ids(library: materials.Library, profile: dict[str, Any]) -> set[str]:
    everything = [m for m in library.materials if m.kind == "rule" and m.valid]
    return {r["id"] for r in rules.select(everything, profile)["required"]}


# ---------------------------------------------------------------- profile：从 diff 反推画像

def cmd_profile(args: argparse.Namespace) -> int:
    repo = _root(args, (".git", "packages", ".wskill"))
    library = _rule_library(repo)
    vocab, table = library.vocab, library.signals
    if not table.loaded:
        return _fail("profile", "SIGNAL_SPEC_MISSING", "没有画像信号表 spec/profile-signals.json", args.json)
    if args.profile == "-":
        given = _read_stdin_json(required=True)
    elif args.profile:
        given = json.loads(Path(args.profile).read_text(encoding="utf-8"))
    else:
        given = {}
    base, mapped, unknown = vocab.normalize(given)
    report = Report("profile")
    for dim, values in unknown.items():
        for value in values:
            report.extend([Diagnostic("profile", "PROFILE_VALUE_UNKNOWN", f"画像 {dim} 的 {value} 不在词表里")])
    if not report.ok:
        emit({**report.to_dict(), "profile": base}, args.json, [d.render() for d in report.diagnostics])
        return 1

    findings: list[infer.Finding] = []
    files: list[dict[str, Any]] = []
    certain: list[str] = []
    languages: list[str] = []
    suggestions: dict[str, list[infer.Finding]] = {}
    if args.diff is not None:
        try:
            text = infer.load_diff(repo, args.diff or None)
        except RuntimeError as error:
            return _fail("profile", "GIT_FAILED", str(error), args.json, 2)
        result = infer.analyze(table, infer.parse_diff(text))
        files = result["files"]
        findings = result["findings"]
        report.extend(infer.check_values(vocab, result["certain"], result["languages"]))
        certain = [op for op in result["certain"] if not vocab.loaded or op in vocab.values("operations")]
        languages = [l for l in result["languages"] if not vocab.loaded or l in vocab.values("languages")]
        suggestions = result["suggestions"]
    profile = infer.merge(base, certain, languages)
    everything = [m for m in library.materials if m.kind == "rule" and m.valid]
    chosen = _selected_ids(library, profile)
    near = rules.near_misses(everything, profile, chosen)

    # 建议补丁：只放「建议」级信号推出的动作；diff 没有证据、只是差一点就命中的动作单列，不进补丁
    patch: dict[str, list[str]] = {}
    suggestion_rows: list[dict[str, Any]] = []
    existing = set(profile.get("operations") or [])
    for op, items in sorted(suggestions.items()):
        if op in existing or (vocab.loaded and op not in vocab.values("operations")):
            continue
        patch.setdefault("operations", []).append(op)
        suggestion_rows.append({"operation": op,
                                "when": (vocab.values("operations").get(op) or {}).get("when", ""),
                                "evidence": [f.to_dict() for f in items[:3]],
                                "unlocks": near.get(op, [])})
    with_patch = infer.merge(profile, patch.get("operations", []), [])
    would_select = sorted(_selected_ids(library, with_patch) - chosen)
    payload = {**report.to_dict(), "base": base, "profile": profile, "patch": patch,
               "files": files, "certain": certain, "languages": languages,
               "findings": [f.to_dict() for f in findings],
               "suggestions": suggestion_rows, "nearMisses": near,
               "wouldSelectWithPatch": would_select,
               "note": "不写画像文件：确定项已在 profile 里，建议项在 patch 里，确认后自己加"}
    lines: list[str] = []
    if args.diff is not None:
        lines.append(f"改动文件 {len(files)} 个：" + "、".join(f["path"] for f in files[:8])
                     + (f" ……共 {len(files)}" if len(files) > 8 else ""))
    if certain or languages:
        lines.append(f"确定项（已并入画像，不改你的文件）：operations += {'、'.join(certain) or '无'}；"
                     f"languages += {'、'.join(languages) or '无'}")
        for f in findings:
            if f.confidence == "certain" and f.operations:
                lines.append(f"  {'、'.join(f.operations)} ← {f.path}:{f.line}（{f.signal}）：{f.detail}")
    else:
        lines.append("确定项：无（没有足够证据；少推比推错好）")
    lines.append("建议画像补丁（建议级信号，确认后自己加进画像；本命令不写文件）：")
    lines.append(json.dumps(patch, ensure_ascii=False, indent=2) if patch else "  （空）")
    for row in suggestion_rows:
        lines.append(f"  {row['operation']}：{row['when']}")
        for ev in row["evidence"]:
            where = f"{ev['path']}:{ev['line']}" if ev["line"] else ev["path"]
            lines.append(f"    证据 {where}（{ev['signal']}）{ev['detail']}")
        if row["unlocks"]:
            lines.append(f"    加上后选中：{'、'.join(row['unlocks'])}")
    if would_select:
        lines.append("接受补丁后会新选中：" + "、".join(would_select))
    if near:
        only_rules = {op: ids for op, ids in near.items() if op not in patch.get("operations", [])}
        if only_rules:
            lines.append("只差 operations、但 diff 里没有证据的动作（不进补丁，自己判断）：")
            for op, ids in list(only_rules.items())[:8]:
                what = (vocab.values("operations").get(op) or {}).get("when", "")
                lines.append(f"  {op}：{what}")
                lines.append(f"    加上后选中：{'、'.join(ids)}")
    lines.append("注：fix-bug / refactor / add-feature / design 与 effects 属意图层，反推器不推——这是分工，不是漏报，需要人补。")
    lines.append("合并后的画像（确定项已并入）：")
    lines.append(json.dumps(profile, ensure_ascii=False, indent=2))
    lines.extend(d.render() for d in report.diagnostics)
    emit(payload, args.json, lines)
    return 0 if report.ok else 1


def _rules_vocab(vocab: Any, args: argparse.Namespace) -> int:
    if not vocab.loaded:
        return _fail("rules", "PROFILE_VOCAB_MISSING", "没有画像词表 spec/profile.json", args.json)
    dims = [args.vocab] if args.vocab else list(vocab.dims)
    unknown = [d for d in dims if d not in vocab.dims]
    if unknown:
        return _fail("rules", "BAD_INPUT", f"没有维度 {unknown[0]}；可选：{'、'.join(vocab.dims)}", args.json, 2)
    lines: list[str] = []
    for dim in dims:
        lines.append(f"{dim}：{vocab.dims[dim].get('title', '')}")
        lines += [f"  {value:<22} {meta.get('when', '')}" for value, meta in vocab.values(dim).items()]
        if vocab.aliases(dim):
            lines.append("  别名：" + "；".join(f"{a}→{'/'.join(t) or '空'}" for a, t in vocab.aliases(dim).items()))
    emit({"ok": True, "command": "rules --vocab", "dimensions": {d: vocab.dims[d] for d in dims}}, args.json, lines)
    return 0


# ---------------------------------------------------------------- scan / gate

def cmd_scan_compare(args: argparse.Namespace) -> int:
    root = _root(args, (".git", ".wskill"))
    try:
        old_words = scan.read_word_list(Path(args.old))
        new_words = scan.read_word_list(Path(args.new))
    except OSError as error:
        return _fail("scan-compare", "BAD_INPUT", str(error), args.json, 2)
    paths = args.paths.split(",") if args.paths else None
    result = scan.compare_rulesets(root, old_words, new_words, legacy_old=args.legacy_old, paths=paths)
    payload = {"command": "scan-compare", **result}
    lines = [f"对拍 {result['files']} 个文件、{result['lines']} 行"
             + ("（旧侧用纯子串匹配）" if args.legacy_old else ""),
             f"消除的命中 {len(result['eliminated'])} 处（逐条人工确认是误伤还是漏判，脚本只列不判）："]
    lines += [f"  {r['path']}:{r['line']}" for r in result["eliminated"]]
    lines.append(f"新增的命中 {len(result['introduced'])} 处（必须为空）：")
    lines += [f"  {r['path']}:{r['line']}" for r in result["introduced"]]
    lines.append("结论：" + ("通过" if result["ok"] else "不通过：新增命中非空"))
    emit(payload, args.json, lines)
    return 0 if result["ok"] else 1




def cmd_scan(args: argparse.Namespace) -> int:
    root = _root(args, (".git",))
    ranges = None
    if args.push:
        mode, ref = "push", None
    elif args.worktree:
        mode, ref = "worktree", None
    elif args.since is not None:
        mode, ref = "since", args.since
    elif args.all:
        mode, ref = "all", None
    else:
        mode, ref = "staged", None
    report = Report("scan", data={"mode": mode, "ref": ref})
    if mode == "since" and not ref:
        report.data["skipped"] = "没有 base ref，跳过"
        emit(report.to_dict(), args.json, ["跳过：没有 base ref"])
        return 0
    denylist = scan.load_denylist(root, args.deny or [])
    cfg = {}
    cfg_path = root / ".wskill" / "config.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except ValueError:
            cfg = {}
    exclude = list(cfg.get("scan", {}).get("exclude", [])) + list(args.exclude or [])
    try:
        if mode == "push":
            ranges = scan.push_ranges(root, sys.stdin.read())
            report.data["ranges"] = [" ".join(revs) for revs in ranges]
        diags, count = scan.scan(scan.added_lines(root, mode, ref, ranges), denylist, exclude)
        if not args.no_size:
            diags += scan.large_files(root, mode, ref, ranges=ranges)
    except (RuntimeError, ValueError) as error:
        report.extend([Diagnostic("scan", "SCAN_FAILED", str(error))])
        emit(report.to_dict(), args.json, [str(error)])
        return 2
    report.extend(diags)
    report.data.update({"lines": count, "denylist_size": len(denylist)})
    lines = [item.render() for item in diags]
    lines.append(f"扫描 {count} 行（模式 {mode}），命中 {len(diags)} 处" +
                 ("；确需保留的行在行尾加注释 wskill-scan: ignore" if diags else ""))
    emit(report.to_dict(), args.json, lines)
    return 0 if report.ok else 1


def cmd_gate(args: argparse.Namespace) -> int:
    root = _root(args, (".wskill", ".git"))
    where = records.locate(root, args.records)
    if args.fresh:
        state = gate.freshness(root, where.gate_record)
        lines = [f"门禁证据：{state['state']}" + (f"（{state['reason']}）" if state.get("reason") else "")]
        if where.outside:
            lines.append(f"门禁记录在仓库外：{where.gate_record}")
        emit({"ok": state["state"] == "fresh", "command": "gate", **state, "records": where.to_dict()}, args.json, lines)
        return 0 if state["state"] == "fresh" else 1
    config_path = args.config or (str(where.gate_config()) if where.gate_config() else None)
    report = gate.run(root, base=args.base, force_all=args.all, only=args.only, dry_run=args.dry_run,
                      config_path=config_path, quick=args.quick)
    if not args.dry_run and not args.only and not args.quick:  # 轻量门禁不写证据：它没跑单测，不能冒充完整验证
        report["recorded"] = gate.record(root, report, where.gate_record)
    report["records"] = where.to_dict()
    lines = gate.render(report)
    if where.outside and report.get("recorded"):
        lines.append(f"门禁记录写在仓库外（{where.note}）：{where.gate_record}")
    emit(report, args.json, lines)
    return 0 if report["ok"] else 1


# ---------------------------------------------------------------- init / install

def cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.directory or ".").resolve()
    if not target.is_dir():
        return _fail("init", "NOT_FOUND", f"目录不存在：{target}", args.json, 2)
    plan, contents = init.build_plan(target, hooks=not args.no_hooks, claude=args.claude)
    if args.apply:
        init.apply(plan, contents)
    payload = {"ok": True, "command": "init", "applied": args.apply, **plan.to_dict()}
    lines = [f"目标：{plan.root}", f"技术栈：{'、'.join(plan.stacks) or '未识别'}"]
    lines += [f"- {item['action']:<10} {item['path']}  {item['note']}" for item in plan.actions]
    lines += [f"FINDING：{item}" for item in plan.findings]
    lines.append("已写入。" if args.apply else "以上是计划，加 --apply 执行（只新增，不覆盖已有文件）。")
    emit(payload, args.json, lines)
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    hosts = [item.strip() for item in args.host.split(",") if item.strip()]
    unknown = [item for item in hosts if item not in install.HOSTS]
    if unknown:
        return _fail("install", "UNKNOWN_HOST", f"未知宿主：{'、'.join(unknown)}；可选 {'、'.join(install.HOSTS)}",
                     args.json, 2)
    root = package_root()
    if not args.uninstall and not install.projected(root):
        return _fail("install", "NOT_PROJECTED", "还没有投影出 Skill；先在本仓库运行 wskill apply", args.json)
    actions = install.plan(hosts, args.only, args.uninstall, args.bin, root)
    if args.apply:
        actions = install.apply(actions)
    conflicts = [item for item in actions if item.get("action") == "conflict"]
    failed = [item for item in actions if item.get("result") == "failed"]
    payload = {"ok": not failed, "command": "install", "applied": args.apply, "actions": actions,
               "conflicts": len(conflicts)}
    lines = [f"- {item.get('result', item['action']):<9} {item['host']:<9} {item['skill']:<20} → {item['target']}"
             + (f"  （{item['note']}）" if item.get("note") else "") for item in actions]
    if not args.apply:
        lines.append("以上是计划，加 --apply 执行；只建软链，已有同名的一律跳过。")
    emit(payload, args.json, lines)
    return 0 if not failed else 1


# ---------------------------------------------------------------- delivery / flow / decide / lesson

def _where(args: argparse.Namespace) -> records.Location:
    return records.locate(_root(args, (".wskill", ".git")), getattr(args, "records", None))


def _delivery_root(args: argparse.Namespace) -> Path:
    """交付记录、决策账本、工作流阶段写在哪：见 records.locate（别人的仓库里默认写到仓库外）。"""
    return _where(args).records_root


def cmd_delivery(args: argparse.Namespace) -> int:
    root = _delivery_root(args)
    try:
        if args.action == "list":
            items = delivery.list_all(root, args.status, args.words)
            payload = {"ok": True, "command": "delivery list", "items": items}
            lines = [f"{item['status']:<12} {item['name']:<40} {item.get('title', '')}" for item in items] or ["没有记录"]
        elif args.action == "show":
            manifest = delivery.load(root, args.name)
            payload = {"ok": True, "command": "delivery show", "manifest": manifest}
            lines = [json.dumps(manifest, ensure_ascii=False, indent=2)]
        elif args.action == "create":
            data = _read_stdin_json() if not args.title else {}
            if args.title:
                data["title"] = args.title
            if args.kind:
                data["kind"] = args.kind
            manifest = delivery.create(root, args.name, data)
            where = _where(args)
            payload = {"ok": True, "command": "delivery create", "manifest": manifest, "records": where.to_dict()}
            path = delivery.manifest_path(root, manifest["name"])
            lines = [f"已建：{manifest['name']}（{path if where.outside else relpath(path, root)}）"]
            if where.outside:
                lines.append(f"记录写在仓库外：{where.note}")
        elif args.action == "update":
            manifest = delivery.update(root, args.name, _read_stdin_json(required=True))
            payload = {"ok": True, "command": "delivery update", "manifest": manifest}
            lines = [f"已更新：{manifest['name']}"]
        else:
            where = _where(args)
            manifest = delivery.close(root, args.name, where.repo_root, where.gate_record)
            payload = {"ok": True, "command": "delivery close", "manifest": manifest}
            lines = [f"已收口：{manifest['name']}"]
    except delivery.DeliveryError as error:
        return _fail(f"delivery {args.action}", error.code, str(error), args.json)
    emit(payload, args.json, lines)
    return 0


def cmd_flow(args: argparse.Namespace) -> int:
    root = _delivery_root(args)
    try:
        if args.action == "start":
            if not args.workflow:
                return _fail("flow start", "BAD_INPUT", "要 --workflow（feature/bugfix/refactor/research/incident）",
                             args.json, 2)
            result = flow.start(root, args.name, args.workflow)
            lines = [f"已绑定 {args.workflow}：{' → '.join(result['state']['stages'])}", f"先写：{result['file']}"]
        elif args.action == "status":
            result = flow.status(root, args.name)
            gates = flow.human_gates(root, result["workflow"])
            result["human_gates"] = gates
            lines = [f"{result['workflow']}：已完成 {result['completed'] or '无'}；当前 {result['current']}；"
                     f"下一步 {result['next']}", f"阶段文件：{result['file']}（{'已填' if result['filled'] else '未填完'}）"]
            if result["current"] in gates:
                lines.append("当前阶段是人工门禁：推进要用户明确同意，并用 --approved-by <用户>")
        else:
            result = flow.advance(root, args.name, args.approved_by)
            lines = [f"已推进；现在是 {result['state']['current'] or '全部完成'}"] + \
                    ([f"写：{result['file']}"] if result["file"] else ["可以 wskill delivery close 收口了（先问用户）"])
    except delivery.DeliveryError as error:
        return _fail(f"flow {args.action}", error.code, str(error), args.json)
    emit({"ok": True, "command": f"flow {args.action}", **result}, args.json, lines)
    return 0


def cmd_decide(args: argparse.Namespace) -> int:
    root = _delivery_root(args)
    try:
        record = flow.decide(root, args.name, _read_stdin_json(required=True))
    except delivery.DeliveryError as error:
        return _fail("decide", error.code, str(error), args.json)
    emit({"ok": True, "command": "decide", "decision": record}, args.json,
         [f"已记录 {record['id']}：{record['type']} {record['action']} — {record['subject']}"])
    return 0


def cmd_decisions(args: argparse.Namespace) -> int:
    root = _delivery_root(args)
    try:
        items = flow.decisions(root, args.name)
    except delivery.DeliveryError as error:
        return _fail("decisions", error.code, str(error), args.json)
    emit({"ok": True, "command": "decisions", "items": items}, args.json,
         [f"{'  ' if d['active'] else '× '}{d['id']} {d['type']:<14} {d['action']:<8} {d['subject']} — {d['reason']}"
          + (f"（取代 {d['supersedes']}）" if d.get("supersedes") else "") for d in items] or ["没有决策记录"])
    return 0


def cmd_lesson(args: argparse.Namespace) -> int:
    root = _root(args) if args.root else package_root()
    folder = root / "notes" / "lessons"
    if args.action == "new":
        tags = [item.strip() for item in (args.tags or "").split(",") if item.strip()]
        try:
            path = lessons.create(folder, args.title, args.kind, tags, args.source or "", args.slug)
        except ValueError as error:
            return _fail("lesson new", "BAD_INPUT", str(error), args.json, 2)
        emit({"ok": True, "command": "lesson new", "path": str(path)}, args.json, [f"已建：{path}"])
        return 0
    if args.action == "churn":
        return _lesson_churn(root, folder, args)
    library = materials.load_library(root)
    items = [m for m in library.materials if m.kind == "lesson"]
    if args.words:
        items = materials.search(items, args.words)
    if args.kind:
        items = [m for m in items if m.meta.get("kind") == args.kind]
    emit({"ok": True, "command": "lesson list", "items": [m.to_dict() for m in items]}, args.json,
         [f"{m.key:<6} [{m.meta.get('kind', '?'):<8}] {m.description}  {m.path}" for m in items]
         or ["没有匹配的经验卡片"])
    return 0


def _lesson_churn(root: Path, folder: Path, args: argparse.Namespace) -> int:
    """存量审计每轮必看：删卡数从 Git 历史算；有轮次台账时按台账分轮（含 0 张的轮次），连续两轮不递减就必须停。"""
    report = Report("lesson churn")
    try:
        git_rounds = lessons.churn(folder, include_worktree=args.worktree or args.record)
        ledger = lessons.load_ledger(folder)
    except RuntimeError as error:
        return _fail("lesson churn", "GIT_FAILED", str(error), args.json, 2)
    except ValueError as error:
        return _fail("lesson churn", "LEDGER_INVALID", str(error), args.json, 2)
    if ledger is None:
        if args.record:
            ledger = []
            verdict = lessons.ledger_verdict(git_rounds, ledger)
        else:
            verdict = lessons.audit_verdict(git_rounds)
            verdict["ledger"] = False
    else:
        verdict = lessons.ledger_verdict(git_rounds, ledger)
    rel = relpath(folder / lessons.LEDGER_NAME, root)
    if verdict.get("unknown"):
        report.extend([Diagnostic(rel, "LEDGER_MISMATCH",
                                  f"台账记了删除、Git 历史里却没删过：{'、'.join(verdict['unknown'])}；"
                                  "删卡数以 Git 为准，改台账")])
    if verdict["stop"]:
        report.extend([Diagnostic(relpath(folder, root), "LESSON_AUDIT_STOP",
                                  f"连续 {verdict['streak']} 轮删卡数没有递减：必须停止存量审计，"
                                  "本轮只收尾已开始的改动，不再找新的合并候选")])
    line = lessons.verdict_line(verdict["current"])
    recorded = None
    if args.record and report.ok:
        recorded, kind_warning = lessons.record_round(folder, verdict, args.note or "", added=args.added,
                                                    kind=args.round_kind, evidence=args.round_evidence or "")
        if kind_warning:
            report.extend([Diagnostic(rel, "LEDGER_KIND_UNPROVEN", kind_warning, level="warning")])
        ledger = lessons.load_ledger(folder) or []
    direction = lessons.direction_shift(ledger or [])
    if direction["trigger"]:
        report.extend([Diagnostic(rel, "LESSON_DIRECTION_SHIFT", direction["message"])])
    report.data.update({**verdict, "line": line, "recorded": recorded, "direction": direction})
    if verdict.get("ledger"):
        lines = [f"审计轮次（台账 {rel}）："]
        for row in verdict["rounds"]:
            trend = "—" if row["decreasing"] is None else ("递减" if row["decreasing"] else "未递减")
            prev = row["previous"] if row["previous"] is not None else "—"
            extra = f"  拆回 {'、'.join(row['restored'])}" if row["restored"] else ""
            lines.append(f"  第 {row['round']:>2} 轮  删 {row['count']:>3} 张  上一轮 {prev:>3}  {trend}{extra}")
        current = verdict["current"]
        pending = "、".join(current["removed"]) or "无"
        lines.append(f"本轮（第 {current['round']} 轮，未登记）：删 {current['count']} 张（{pending}）"
                     + (f"，拆回 {'、'.join(current['restored'])}" if current["restored"] else ""))
    else:
        lines = ["删过卡的提交（按时间；没有轮次台账，0 张的轮次看不到，建议用 --record 建台账）："]
        for row in verdict["rounds"]:
            trend = "—" if row["decreasing"] is None else ("递减" if row["decreasing"] else "未递减")
            prev = row["previous"] if row["previous"] is not None else "—"
            lines.append(f"  {row['commit']:<9} 删 {row['count']:>3} 张  上一轮 {prev:>3}  {trend}  {row['subject'][:40]}")
        if verdict["restored"]:
            lines.append(f"拆回的卡（删后又恢复，不抵扣删卡数）：{'、'.join(verdict['restored'])}")
    lines.append(line)
    lines.extend(item.render() for item in report.diagnostics)
    if recorded is not None:
        lines.append(f"已登记第 {recorded['round']} 轮到 {rel}")
    lines.append("转方向判定：" + direction["message"])
    lines.append("结论：" + ("必须停止存量审计" if verdict["stop"] else "未触发停止条件"))
    emit(report.to_dict(), args.json, lines)
    return 0 if report.ok else 1


def cmd_project_context(args: argparse.Namespace) -> int:
    """只读生成项目上下文；unknown 是合法结果，不代表命令失败。"""
    data, diags = projectcontext.build_project_context(
        Path(args.project_root),
        contract_path=Path(args.contract) if args.contract else None,
        overrides_path=Path(args.overrides) if args.overrides else None,
    )
    report = Report("project-context")
    report.extend(diags)
    if report.ok:
        report.data["context"] = data
        if args.output:
            try:
                Path(args.output).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            except OSError as error:
                return _fail("project-context", "PROJECT_CONTEXT_WRITE_FAILED", str(error), args.json, 2)
            report.data["output"] = args.output
    payload = report.to_dict()
    if report.ok:
        contract = data["taskContract"]
        lines = [
            f"项目：{data['projectRoot']}",
            "语言（推断）：" + ("、".join(data["inferred"]["languages"]) or "unknown"),
            f"指令文件（发现）：{len(data['detected']['instructionFiles'])} 个",
            f"任务目标（契约）：{contract['goal'] or 'unknown'}",
            f"验收命令：{len(contract['acceptanceCommands'])} 条；未知项：{'、'.join(data['unknown']) or '无'}",
            f"人工覆盖：{len(data['overrides'])} 条",
        ]
    else:
        lines = [item.render() for item in report.diagnostics]
    emit(payload, args.json, lines)
    return 0 if report.ok else 1


def cmd_run_result(args: argparse.Namespace) -> int:
    """校验 loom/Node 运行结果；合法时输出 JSON 摘要并可选写 Markdown。"""
    if args.path == "-":
        raw = sys.stdin.read()
        where = "stdin"
    else:
        source = Path(args.path)
        if not source.is_file():
            return _fail("run-result", "RUN_RESULT_FILE_MISSING", f"运行结果不存在：{args.path}", args.json, 2)
        raw = source.read_text(encoding="utf-8")
        where = args.path
    try:
        data = json.loads(raw)
    except ValueError as error:
        return _fail("run-result", "RUN_RESULT_INVALID_JSON", f"{where} 不是合法 JSON：{error}", args.json, 2)
    report = Report("run-result")
    report.extend(runresult.validate_result(data, where))
    if report.ok and args.require == "verified" and not (
            data["status"] == "success" and data["verification"]["status"] == "verified"):
        report.diagnostics.append(Diagnostic(
            where, "RUN_RESULT_NOT_VERIFIED",
            "门禁要求 status=success 且 verification.status=verified；契约合法不等于任务已核验"))
    payload: dict[str, Any]
    if report.ok:
        summary = runresult.build_summary(data)
        report.data["summary"] = summary
        report.data["resultHash"] = summary["resultHash"]
        if args.markdown_out:
            try:
                Path(args.markdown_out).write_text(runresult.render_markdown(data), encoding="utf-8")
            except OSError as error:
                return _fail("run-result", "RUN_RESULT_SUMMARY_WRITE_FAILED",
                             f"无法写 Markdown 摘要：{error}", args.json, 2)
            report.data["markdownOut"] = args.markdown_out
        payload = report.to_dict()
        lines = runresult.render_markdown(data).splitlines()
    else:
        payload = report.to_dict()
        lines = [item.render() for item in report.diagnostics]
    emit(payload, args.json, lines)
    return 0 if report.ok else 1


def cmd_fingerprint(args: argparse.Namespace) -> int:
    print(evidence.plan_fingerprint(_read_stdin_json(required=True)))
    return 0


def cmd_claims(args: argparse.Namespace) -> int:
    """核对证据声明台账：层级、归属、独立性是否站得住。台账文件缺失也失败（fail closed）。"""
    if args.path and args.path != "-":
        source = Path(args.path)
        if not source.is_file():
            return _fail("claims", "CLAIMS_FILE_MISSING",
                         f"台账文件不存在：{args.path}（声明台账是提交前检查的一部分，不能用删除它来绕过）",
                         args.json, 2)
        raw = source.read_text(encoding="utf-8")
        where = args.path
    else:
        raw = sys.stdin.read()
        where = "stdin"
    try:
        data = json.loads(raw)
    except ValueError as error:
        raise SystemExit(f"{where} 不是合法 JSON：{error}")
    diags, verdicts = claims.check_claims(data, where)
    report = Report("claims")
    report.extend(diags)
    report.data["claims"] = verdicts
    payload = report.to_dict()
    lines = [item.render() for item in report.diagnostics]
    for verdict in verdicts:
        lines.append(f"{verdict['id']}（{verdict.get('layer', '?')}，"
                     f"简历集合={'是' if verdict.get('resume') else '否'}）："
                     f"独立佐证 {verdict.get('independent', 0)} 条、本人实现 {verdict.get('mine', 0)} 条、"
                     f"反例 {verdict.get('counterexamples', 0)} 条 → "
                     + ("成立" if verdict.get("ok") and not verdict.get("warnings")
                        else "成立但证据不足" if verdict.get("ok") else "不成立"))
    lines.append(f"核对 {len(verdicts)} 条声明：{payload['errors']} 个错误，{payload['warnings']} 个提示")
    emit(payload, args.json, lines)
    return 0 if report.ok else 1


def cmd_redact(args: argparse.Namespace) -> int:
    raw = sys.stdin.read()
    try:
        print(json.dumps(evidence.redact(json.loads(raw)), ensure_ascii=False, indent=2))
    except ValueError:
        print(evidence.redact(raw), end="")
    return 0


# ---------------------------------------------------------------- parser

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wskill", description="wentao-skill：AI 编程工程纪律工具箱")
    parser.add_argument("--version", action="version", version=f"wskill {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, help_text: str) -> argparse.ArgumentParser:
        child = sub.add_parser(name, help=help_text)
        child.add_argument("--json", action="store_true", help="输出一行 JSON")
        child.add_argument("--root", help="从这个目录往上找仓库根（默认当前目录）")
        return child

    p = add("check", "检查包、物料、偏好与经验卡片")
    p.add_argument("paths", nargs="*")
    p.set_defaults(func=cmd_check)

    p = add("list", "列出物料与选择状态")
    p.add_argument("--all", action="store_true", help="包括未选中的")
    p.add_argument("--kind", choices=("skill", "rule", "doc", "agents-md"))
    p.set_defaults(func=cmd_list)

    p = add("search", "搜索物料")
    p.add_argument("words", nargs="*")
    p.add_argument("--tag", action="append", help="维度=值，可重复")
    p.add_argument("--ignore-include", action="store_true", help="也搜未选中的物料")
    p.set_defaults(func=cmd_search)

    p = add("tags", "查标签词表")
    p.add_argument("dimension", nargs="?")
    p.add_argument("value", nargs="?")
    p.set_defaults(func=cmd_tags)

    p = add("apply", "按选择投影 Skill 与索引")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--if-changed", action="store_true", help="输入没变就不投影")
    group.add_argument("--check", action="store_true", help="只看是否最新，不投影")
    p.add_argument("--target", help="投影到哪个目录（默认物料仓本身）")
    p.set_defaults(func=cmd_apply)

    p = add("config", "看或改选择")
    p.add_argument("action", choices=("get", "set"))
    p.set_defaults(func=cmd_config)

    p = add("pref", "偏好")
    p.add_argument("action", choices=("list", "get", "set"))
    p.add_argument("name", nargs="?")
    p.add_argument("value", nargs="?")
    p.set_defaults(func=cmd_pref)

    p = add("scene", "场景")
    p.add_argument("action", choices=("list", "apply", "save", "delete"))
    p.add_argument("key", nargs="?")
    p.add_argument("--name")
    p.add_argument("--yes", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_scene)

    p = add("rules", "按任务画像选出必须读的 Rule")
    p.add_argument("--profile", help="画像 JSON 文件；- 表示从 stdin 读")
    p.add_argument("--ignore-include", action="store_true", help="也从未选中的 Rule 里选")
    p.add_argument("--vocab", nargs="?", const="", help="列出画像受控词表（可指定维度）；写画像前从这里挑词")
    p.set_defaults(func=cmd_rules)

    p = add("profile", "从 diff 反推任务画像：确定项进画像，建议项打印补丁（不写文件）。不推 fix-bug 等意图层动作与 effects，那是分工不是漏报")
    p.add_argument("--diff", nargs="?", const="", default=None,
                   help="反推一次改动：不给值=未提交改动（含未跟踪文件）；给值则交给 git diff，如 HEAD~1、A..B")
    p.add_argument("--profile", help="已有画像 JSON 文件；- 表示从 stdin 读；缺省为空画像")
    p.set_defaults(func=cmd_profile)

    p = add("scan-compare", "新旧敏感词规则集对拍：列出消除/新增的命中，新增非空即失败")
    p.add_argument("--old", required=True, help="旧规则集（每行一个词）")
    p.add_argument("--new", required=True, help="新规则集")
    p.add_argument("--legacy-old", action="store_true", help="旧侧用纯子串匹配（复现标识符边界引入前的行为）")
    p.add_argument("--paths", help="只扫这些文件（逗号分隔）；默认全仓跟踪 + 未跟踪文件")
    p.set_defaults(func=cmd_scan_compare)

    p = add("scan", "扫描敏感信息与大文件")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--staged", action="store_true", help="暂存区（默认）")
    g.add_argument("--worktree", action="store_true", help="全部未提交改动 + 未跟踪文件")
    g.add_argument("--since", metavar="REF", help="REF...HEAD 新增的行和提交")
    g.add_argument("--all", action="store_true", help="所有被跟踪文件")
    g.add_argument("--push", action="store_true", help="pre-push 用：从 stdin 读要推送的引用，逐提交扫要推上去的提交")
    p.add_argument("--deny", action="append", help="额外敏感词，可重复")
    p.add_argument("--exclude", action="append", help="排除的路径通配，可重复")
    p.add_argument("--no-size", action="store_true", help="不查大文件")
    p.set_defaults(func=cmd_scan)

    p = add("gate", "按改动路径跑验证门禁")
    p.add_argument("--records", help="记录写到这个目录（交付、决策、门禁记录）；默认 wskill 管理的项目写仓库内、别人的仓库写到 $WSKILL_HOME/state/ 下")
    p.add_argument("--base", help="比较的 base ref（默认上游分支或 origin/HEAD）")
    p.add_argument("--all", action="store_true", help="不管改动，全跑")
    p.add_argument("--only", action="append", help="只跑指定名字的检查，可重复")
    p.add_argument("--dry-run", action="store_true", help="只列出会跑什么")
    p.add_argument("--fresh", action="store_true", help="不跑检查，只看最近一次门禁是否覆盖当前代码")
    p.add_argument("--config", help="门禁配置路径（默认 .wskill/gate.json）")
    p.add_argument("--quick", action="store_true", help="轻量：只跑 static / metric，供 pre-commit；不写门禁证据")
    p.set_defaults(func=cmd_gate)

    p = add("init", "给项目铺 Agent 工作台骨架")
    p.add_argument("directory", nargs="?")
    p.add_argument("--apply", action="store_true", help="真正写入（默认只列计划）")
    p.add_argument("--no-hooks", action="store_true", help="不装提交前扫描 hook")
    p.add_argument("--claude", action="store_true", help="同时生成只含 @AGENTS.md 的 CLAUDE.md")
    p.set_defaults(func=cmd_init)

    p = add("install", "把投影出的 Skill 软链到各 Agent 宿主")
    p.add_argument("--host", default="claude,codex,agents", help=f"逗号分隔，可选：{','.join(install.HOSTS)}")
    p.add_argument("--only", action="append", help="只装指定 Skill，可重复")
    p.add_argument("--apply", action="store_true", help="真正执行（默认只列计划）")
    p.add_argument("--uninstall", action="store_true", help="删除指向本仓的软链")
    p.add_argument("--bin", action="store_true", help="同时把 wskill 命令链到 ~/.local/bin")
    p.set_defaults(func=cmd_install)

    p = add("delivery", "交付记录")
    p.add_argument("--records", help="记录写到这个目录（交付、决策、门禁记录）；默认 wskill 管理的项目写仓库内、别人的仓库写到 $WSKILL_HOME/state/ 下")
    p.add_argument("action", choices=("list", "show", "create", "update", "close"))
    p.add_argument("name", nargs="?", help="create 时写 slug；其余写完整名字")
    p.add_argument("words", nargs="*", help="list 的关键词")
    p.add_argument("--status", choices=delivery.STATUSES)
    p.add_argument("--title")
    p.add_argument("--kind", choices=delivery.KINDS)
    p.set_defaults(func=cmd_delivery)

    p = add("flow", "交付的阶段状态机")
    p.add_argument("--records", help="记录写到这个目录（交付、决策、门禁记录）；默认 wskill 管理的项目写仓库内、别人的仓库写到 $WSKILL_HOME/state/ 下")
    p.add_argument("action", choices=("start", "status", "advance"))
    p.add_argument("name")
    p.add_argument("--workflow")
    p.add_argument("--approved-by", dest="approved_by", help="人工门禁阶段推进时必填：明确放行的用户")
    p.set_defaults(func=cmd_flow)

    p = add("decide", "往交付的决策账本追加一条（stdin JSON）")
    p.add_argument("--records", help="记录写到这个目录（交付、决策、门禁记录）；默认 wskill 管理的项目写仓库内、别人的仓库写到 $WSKILL_HOME/state/ 下")
    p.add_argument("name")
    p.set_defaults(func=cmd_decide)

    p = add("decisions", "列出交付的决策账本")
    p.add_argument("--records", help="记录写到这个目录（交付、决策、门禁记录）；默认 wskill 管理的项目写仓库内、别人的仓库写到 $WSKILL_HOME/state/ 下")
    p.add_argument("name")
    p.set_defaults(func=cmd_decisions)

    p = add("lesson", "经验卡片")
    p.add_argument("action", choices=("new", "list", "churn"))
    p.add_argument("words", nargs="*", help="list 的关键词")
    p.add_argument("--worktree", action="store_true", help="churn 把未提交的改动算作本轮")
    p.add_argument("--record", action="store_true", help="churn 把本轮（含 0 张）登记进 notes/lessons/audit-rounds.json")
    p.add_argument("--note", help="churn --record 时这一轮的说明")
    p.add_argument("--added", type=int, help="churn --record 时本轮新增卡数；不写按未提交的新卡数算（本轮早些时候已提交的要自己补上）")
    p.add_argument("--round-evidence", help="kind=engineering 的凭据：MR 号或 commit（没有凭据按未知处理）")
    p.add_argument("--round-kind", dest="round_kind", choices=("evidence", "audit", "engineering", "docs"),
                   help="本轮性质：engineering 表示有工程 / 真实任务产出，会打断「零产出转方向」的连续计数")
    p.add_argument("--title")
    p.add_argument("--kind", choices=materials.LESSON_KINDS)
    p.add_argument("--tags", help="逗号分隔")
    p.add_argument("--source", help="出处（脱敏）")
    p.add_argument("--slug", help="文件名里的英文短名")
    p.set_defaults(func=cmd_lesson)

    p = add("fingerprint", "计算 stdin 里计划 JSON 的指纹")
    p.set_defaults(func=cmd_fingerprint)

    p = add("run-result", "校验 schemaVersion=1 的 loom 运行结果，输出 JSON 与 Markdown 任务交付摘要")
    p.add_argument("path", help="运行结果 JSON 文件；- 表示从 stdin 读")
    p.add_argument("--require", choices=("verified",), help="额外要求 success + verified，供交付门禁使用")
    p.add_argument("--markdown-out", help="校验通过后写 Markdown 交付摘要")
    p.set_defaults(func=cmd_run_result)

    p = add("project-context", "只读探测项目指令、依赖、测试/CI 与任务契约；不执行被扫描项目的脚本")
    p.add_argument("project_root", help="任意本地项目根目录")
    p.add_argument("--contract", help="任务契约 JSON；缺省读项目内 .agent/task-contract.json")
    p.add_argument("--overrides", help="人工覆盖 JSON；缺省读项目内 .agent/overrides.json")
    p.add_argument("--output", help="把完整 project-context JSON 写到这个文件")
    p.set_defaults(func=cmd_project_context)

    p = add("claims", "核对证据声明台账：证据层级、成果归属、独立性是否站得住（缺省从 stdin 读）")
    p.add_argument("path", nargs="?", help="台账 JSON 文件；缺省或 - 表示从 stdin 读")
    p.set_defaults(func=cmd_claims)

    p = add("redact", "脱敏 stdin 里的 JSON 或文本")
    p.set_defaults(func=cmd_redact)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "delivery":
        if args.action != "list" and not args.name:
            parser.error(f"delivery {args.action} 需要名字")
        if args.action == "list" and args.name:
            args.words = [args.name, *args.words]
    if args.command == "lesson" and args.action == "new" and (not args.title or not args.kind):
        parser.error("lesson new 需要 --title 和 --kind")
    if args.command == "pref" and args.action in ("get", "set") and not args.name:
        parser.error(f"pref {args.action} 需要偏好全名（包/偏好名）")
    if args.command == "pref" and args.action == "set" and args.value is None:
        parser.error("pref set 需要值")
    if args.command == "scene" and args.action != "list" and not args.key:
        parser.error(f"scene {args.action} 需要场景标识")
    if args.command == "tags" and args.value and not args.dimension:
        parser.error("tags 先写维度再写值")
    return args.func(args)
