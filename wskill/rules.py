"""规则按任务选择：写一份任务画像（TaskProfile），选出这次必须读的 Rule。

思路：规则不全量预加载，而是按「这次任务碰了什么」惰性选择；
进实现、提交前再按实际 diff 重选一次（画像会随着理解加深而变化）。

Rule 头部可选字段::

    when:                  # 每个键是一个画像维度；键之间是「且」，同一键的多个值是「或」
      operations: [code-change, commit]
      languages: [java]
    always: true           # 不看画像，每次都选（红线类规则）
    phases: [design, verify]        # 在哪些阶段必须遵守（只做展示）
    requires: [other-rule-id]       # 选中我时一并选中的规则
    verification: [timeout, retry]  # 验证键：verify 阶段要逐项给出证据

TaskProfile（JSON）::

    {"operations": ["code-change", "call-external"], "languages": ["python"],
     "surfaces": ["http"], "effects": ["money"], "phase": "design"}

画像里没写某个维度时，用到这个维度的规则返回 ``unresolved``（不确定，不当成「不命中」），
直到画像补全。没有 ``when`` 也没有 ``always`` 的规则只能搜到，不会被自动选中。
"""

from __future__ import annotations

from typing import Any

from wskill.materials import WHEN_KEYS, Material

PROFILE_KEYS = WHEN_KEYS


def _match(when: dict[str, list[str]], profile: dict[str, Any]) -> str:
    """返回 matched / not-matched / unresolved。"""
    unresolved = False
    for key, wanted in when.items():
        if key not in profile:
            unresolved = True
            continue
        have = profile[key]
        have = [have] if isinstance(have, str) else list(have or [])
        if not set(have) & set(wanted):
            return "not-matched"
    return "unresolved" if unresolved else "matched"


def select(rules: list[Material], profile: dict[str, Any]) -> dict[str, Any]:
    by_id = {rule.key: rule for rule in rules}
    required: dict[str, dict[str, Any]] = {}
    unresolved: list[dict[str, Any]] = []
    missing_dims: set[str] = set()

    def add(rule: Material, reason: str) -> None:
        if rule.key in required:
            return
        required[rule.key] = {
            "id": rule.key, "level": rule.level, "path": rule.path, "reason": reason,
            "description": rule.description,
            "phases": rule.meta.get("phases") or [], "verification": rule.meta.get("verification") or [],
        }
        for dep in rule.meta.get("requires") or []:
            if dep in by_id:
                add(by_id[dep], f"被 {rule.key} 依赖")
            else:
                unresolved.append({"id": dep, "reason": f"{rule.key} 依赖的规则不存在"})

    for rule in sorted(rules, key=lambda r: r.key):
        if rule.meta.get("always") is True:
            add(rule, "always")
            continue
        when = rule.meta.get("when")
        if not isinstance(when, dict) or not when:
            continue
        outcome = _match(when, profile)
        if outcome == "matched":
            add(rule, "画像命中：" + "、".join(f"{k}∈{v}" for k, v in when.items()))
        elif outcome == "unresolved":
            dims = [k for k in when if k not in profile]
            missing_dims.update(dims)
            unresolved.append({"id": rule.key, "reason": f"画像缺维度：{', '.join(dims)}", "path": rule.path})
    unresolved = [u for u in unresolved if u["id"] not in required]
    return {
        "required": list(required.values()),
        "unresolved": unresolved,
        "missingDimensions": sorted(missing_dims),
        "verification": sorted({v for r in required.values() for v in r["verification"]}),
    }



def near_misses(rules: list[Material], profile: dict[str, Any], chosen: set[str]) -> dict[str, list[str]]:
    """只差 operations 就会选中的规则，按缺的 operations 取值分组。

    其他维度都命中（不是缺维度），只有 operations 没交集：多半是画像只写了 code-change 这类通用动作，
    没写这次真正碰到的专项动作（change-storage-format、call-external……）。让写画像的人自己判断要不要加。
    """
    if "operations" not in profile:
        return {}
    grouped: dict[str, list[str]] = {}
    for rule in sorted(rules, key=lambda r: r.key):
        when = rule.meta.get("when")
        if rule.key in chosen or not isinstance(when, dict) or "operations" not in when:
            continue
        rest = {k: v for k, v in when.items() if k != "operations"}
        # 只有 operations 一维、或另外只有 effects 的规则，对几乎所有任务都「只差一点」（user-facing、data 太常见），
        # 列出来没有信息量：第十八轮前端任务里它们占满了这一节。要求至少一个落点维度（层、语言、端）也命中。
        if not set(rest) - {"effects"} or _match(rest, profile) != "matched":
            continue
        if _match({"operations": when["operations"]}, profile) == "matched":
            continue
        for value in when["operations"]:
            grouped.setdefault(str(value), []).append(rule.key)
    return dict(sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0])))
