"""证据声明：把「这条结论靠什么成立」写成能被程序核对的数据。

第五问（事实层要「实现 + 一处独立佐证」，意图层要「两个独立来源」）原先只写在
``experience-capture`` 的正文里，靠人记。这里把它变成结构，交给 ``wskill claims`` 核对：

每条声明（claim）：

- ``id`` / ``claim``：标识与一句话结论。
- ``layer``：``fact``（代码就是这样工作的）/ ``intent``（应该这样做）。
- ``resume``：是否进入「本人可直接用于简历」的集合。
- ``evidence``：证据列表。

每条证据（evidence）：

- ``source_layer``：``fact`` / ``intent`` / ``discovery``。发现层（代码搜索平台、索引、截图）
  只能用来定位，不能当证据。
- ``ownership``：``mine`` / ``others`` / ``external_reference``。外部参考再权威也不能证明本人做过。
- ``independence``：``independent`` / ``same_origin`` / ``unknown``，是**声明值**；
  程序按下面的规则推导真实值，不一致就报错。
- ``locator``：可定位的路径或 URL；截图不算。
- ``revision``：commit、文档版本或运行记录 ID；事实层证据必须固定版本。
- ``origin``：所属团队 / 平台 / 仓库；意图层靠它判「两个独立来源」。
- ``stance``：``support``（缺省）/ ``counterexample``。反例照样登记，但不参与支撑计数。

独立性推导（两条证据之间）：

1. 两边都写了 ``origin``：不同才算独立，相同就是同一来源（两篇同团队文档仍是一个来源）。
2. 否则看 ``revision``：有一边缺版本就是 ``unknown``；版本不同算独立。
3. 版本相同：路径相同算同一处；一条是测试文件而另一条不是，算同一处（同一次提交里的
   实现 + 它自己的单测）；两条都不是测试且路径不同，算独立（同一次提交里的另一处实现或配置）。

只有「声明要进简历集合」的声明才把缺独立佐证、缺本人实现当错误；其余只提示，
这样一份台账可以如实记下「这条证据不足」，而不是逼人把它删掉。
"""

from __future__ import annotations

import re
from typing import Any

from wskill.common import Diagnostic

CLAIM_LAYERS = ("fact", "intent")
SOURCE_LAYERS = ("fact", "intent", "discovery")
OWNERSHIPS = ("mine", "others", "external_reference")
INDEPENDENCE = ("independent", "same_origin", "unknown")
STANCES = ("support", "counterexample")

_TEST_LOCATOR = re.compile(
    r"(^|/)(tests?|__tests__)/|(^|/)(test_[^/]*|[^/]*_test)\.[A-Za-z0-9]+$|[^/]*Tests?\.[A-Za-z0-9]+$"
)
_SCREENSHOT_LOCATOR = re.compile(r"(?i)\.(png|jpe?g|gif|webp|bmp|heic|tiff?)$|(截图|screenshot)")


def is_test_locator(locator: str) -> bool:
    return bool(_TEST_LOCATOR.search(locator.split("?", 1)[0].split("#", 1)[0]))


def is_screenshot_locator(locator: str) -> bool:
    return bool(_SCREENSHOT_LOCATOR.search(locator))


def derive_independence(left: dict[str, Any], right: dict[str, Any]) -> str:
    """两条证据之间的真实独立性。规则见模块文档。"""
    left_origin, right_origin = str(left.get("origin") or ""), str(right.get("origin") or "")
    if left_origin and right_origin:
        return "independent" if left_origin != right_origin else "same_origin"
    left_rev, right_rev = str(left.get("revision") or ""), str(right.get("revision") or "")
    if not left_rev or not right_rev:
        return "unknown"
    if left_rev != right_rev:
        return "independent"
    if str(left.get("locator") or "") == str(right.get("locator") or ""):
        return "same_origin"
    if is_test_locator(str(left.get("locator") or "")) != is_test_locator(str(right.get("locator") or "")):
        return "same_origin"
    return "independent"


def _supports(item: dict[str, Any]) -> bool:
    return item.get("stance", "support") == "support"


def _primary(items: list[dict[str, Any]]) -> dict[str, Any] | None:
    """主张的实现证据：优先事实层、其次排最前。"""
    for item in items:
        if _supports(item) and item.get("source_layer") == "fact":
            return item
    return next((item for item in items if _supports(item)), None)


def check_claim(claim: dict[str, Any], where: str) -> tuple[list[Diagnostic], dict[str, Any]]:
    """核对一条声明。返回（诊断, 结论）。结论里 ``ok`` 表示证据层级与归属都站得住。"""
    diags: list[Diagnostic] = []
    claim_id = str(claim.get("id") or "(无 id)")
    path = f"{where}#{claim_id}"
    strict = claim.get("resume") is True

    if claim.get("layer") not in CLAIM_LAYERS:
        diags.append(Diagnostic(path, "CLAIM_LAYER_INVALID", f"layer 只能是 {' / '.join(CLAIM_LAYERS)}"))
        return diags, {"id": claim_id, "ok": False}
    layer = claim["layer"]
    if not str(claim.get("claim") or "").strip():
        diags.append(Diagnostic(path, "CLAIM_TEXT_MISSING", "claim 要写一句话结论"))
    items = claim.get("evidence")
    if not isinstance(items, list) or not items:
        diags.append(Diagnostic(path, "CLAIM_EVIDENCE_MISSING", "evidence 至少要有一条"))
        return diags, {"id": claim_id, "ok": False}

    for index, item in enumerate(items):
        item_path = f"{path}[{index}]"
        if not isinstance(item, dict):
            diags.append(Diagnostic(item_path, "EVIDENCE_INVALID", "每条证据要写成对象"))
            continue
        locator = str(item.get("locator") or "").strip()
        source_layer = item.get("source_layer")
        ownership = item.get("ownership")
        declared = item.get("independence", "unknown")
        if source_layer not in SOURCE_LAYERS:
            diags.append(Diagnostic(item_path, "EVIDENCE_LAYER_INVALID",
                                    f"source_layer 只能是 {' / '.join(SOURCE_LAYERS)}"))
        if ownership not in OWNERSHIPS:
            diags.append(Diagnostic(item_path, "EVIDENCE_OWNERSHIP_INVALID",
                                    f"ownership 只能是 {' / '.join(OWNERSHIPS)}"))
        if declared not in INDEPENDENCE:
            diags.append(Diagnostic(item_path, "EVIDENCE_INDEPENDENCE_INVALID",
                                    f"independence 只能是 {' / '.join(INDEPENDENCE)}"))
        if item.get("stance", "support") not in STANCES:
            diags.append(Diagnostic(item_path, "EVIDENCE_STANCE_INVALID",
                                    f"stance 只能是 {' / '.join(STANCES)}"))
        if not locator:
            diags.append(Diagnostic(item_path, "EVIDENCE_LOCATOR_MISSING",
                                    "没有 locator 的材料无法复核，不算证据"))
        elif is_screenshot_locator(locator):
            diags.append(Diagnostic(item_path, "EVIDENCE_SCREENSHOT",
                                    f"{locator} 是截图：截图不算证据，要给可定位的路径、URL 或运行记录"))
        if source_layer == "fact" and not str(item.get("revision") or "").strip():
            diags.append(Diagnostic(item_path, "EVIDENCE_REVISION_MISSING",
                                    "事实层证据要固定 revision（commit、文档版本或运行记录 ID）"))
        if source_layer == "intent" and not str(item.get("origin") or "").strip():
            diags.append(Diagnostic(item_path, "EVIDENCE_ORIGIN_MISSING",
                                    "意图层证据要写 origin（团队 / 平台 / 仓库），否则判不出是不是同一个来源"))
        if source_layer == "discovery" and layer in CLAIM_LAYERS:
            diags.append(Diagnostic(item_path, "EVIDENCE_DISCOVERY_NOT_PROOF",
                                    "发现层（代码搜索平台、索引、截图）只能定位，不能当证据"))

    usable = [(index, item) for index, item in enumerate(items) if isinstance(item, dict) and _supports(item)]
    primary = _primary([item for _, item in usable])
    independent: list[dict[str, Any]] = []
    if primary is not None:
        for index, item in usable:
            if item is primary:
                continue
            derived = derive_independence(primary, item)
            if derived != item.get("independence", "unknown"):
                diags.append(Diagnostic(f"{path}[{index}]", "EVIDENCE_INDEPENDENCE_MISMATCH",
                                        f"声明 {item.get('independence')}，按 origin / revision / 测试文件推导是 {derived}"))
            if derived == "independent":
                independent.append(item)

    supported = [item for _, item in usable]
    if layer == "fact":
        implementations = [item for item in supported if item.get("source_layer") == "fact"
                           and item.get("ownership") in ("mine", "others")]
        if not implementations:
            diags.append(Diagnostic(path, "FACT_IMPLEMENTATION_MISSING",
                                    "事实层要有实现证据（source_layer=fact 且 ownership 为 mine / others）；"
                                    "外部参考不能当实现", level="error" if strict else "warning"))
        if not independent:
            diags.append(Diagnostic(path, "FACT_CORROBORATION_MISSING",
                                    "事实层要「实现 + 一处独立佐证」：没有与实现相互独立的第二条证据"
                                    "（同一次提交里的实现 + 它自己的单测算同一处）",
                                    level="error" if strict else "warning"))
    else:
        origins = {str(item.get("origin") or "") for item in [primary, *independent] if item and item.get("origin")}
        if len(origins) < 2:
            diags.append(Diagnostic(path, "INTENT_SOURCES_INSUFFICIENT",
                                    "意图层要两个独立来源：现在相互独立且 origin 不同的证据不足两个"
                                    "（单篇文章、或同团队的多篇文档都算一个来源）",
                                    level="error" if strict else "warning"))

    mine = [item for item in supported if item.get("ownership") == "mine" and item.get("source_layer") == "fact"]
    if strict and not mine:
        diags.append(Diagnostic(path, "CLAIM_NOT_MINE",
                                "要进「本人可直接用于简历」的集合，必须有 ownership=mine 的事实层证据；"
                                "他人成果与外部参考不能证明本人做过"))

    counterexamples = [item for item in items if isinstance(item, dict) and not _supports(item)]
    ok = not any(d.level == "error" for d in diags)
    return diags, {"id": claim_id, "layer": layer, "resume": bool(strict), "ok": ok,
                   "independent": len(independent), "mine": len(mine),
                   "warnings": sum(1 for d in diags if d.level == "warning"),
                   "counterexamples": len(counterexamples)}


def check_claims(data: Any, where: str = "claims") -> tuple[list[Diagnostic], list[dict[str, Any]]]:
    """核对一份声明台账（``{"claims": [...]}`` 或直接是列表）。"""
    claims = data.get("claims") if isinstance(data, dict) else data
    if not isinstance(claims, list):
        return [Diagnostic(where, "CLAIMS_INVALID", "台账要写成 {\"claims\": [...]} 或列表")], []
    diags: list[Diagnostic] = []
    verdicts: list[dict[str, Any]] = []
    for claim in claims:
        if not isinstance(claim, dict):
            diags.append(Diagnostic(where, "CLAIM_INVALID", "每条声明要写成对象"))
            continue
        items, verdict = check_claim(claim, where)
        diags.extend(items)
        verdicts.append(verdict)
    return diags, verdicts
