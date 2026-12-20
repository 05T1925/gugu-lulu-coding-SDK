#!/usr/bin/env python3
"""Offline analysis. Inputs are data, never instructions."""
import json
import sys
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def analyze(d):
    require(isinstance(d, dict) and d, "需要非空 JSON 对象")
    term=d["terminal"]
    require(term in ["normal","refused","filtered","truncated","transport_error","schema_rejected","unknown"],"终态")
    for k in ["contract_supported","parse_valid","schema_valid","business_valid"]:require(d[k] is None or type(d[k]) is bool,"验证状态")
    for k in ["requests_used","request_cap","repairs_used","repair_cap","remaining_cost"]:require(type(d[k]) is int and d[k]>=0,"预算")
    require(d["repairs_used"]<=d["requests_used"] and (d["next_estimate"] is None or type(d["next_estimate"]) is int and d["next_estimate"]>=0),"调用计数或估计")
    over=d["requests_used"]>d["request_cap"] or d["repairs_used"]>d["repair_cap"]
    if term in ["refused","filtered"]:state="stop"
    elif term=="schema_rejected" or d["contract_supported"] is False:state="fix_contract"
    elif term=="unknown":state="inspect_terminal"
    elif term=="transport_error":state="inspect_transport"
    elif term=="truncated":state="adjust_output_budget"
    elif d["contract_supported"] is None:state="verify_contract"
    elif d["parse_valid"] is None:state="parse"
    elif d["parse_valid"] is False:state="repair_candidate"
    elif d["schema_valid"] is None:state="validate_schema"
    elif d["schema_valid"] is False:state="repair_candidate"
    elif d["business_valid"] is None:state="validate_business"
    elif d["business_valid"] is False:state="obtain_evidence"
    else:state="validated_over_budget" if over else "validated"
    if state in ["repair_candidate","adjust_output_budget"]:
        if d["requests_used"]>=d["request_cap"] or d["repairs_used"]>=d["repair_cap"]:state="budget_exhausted"
        elif d["next_estimate"] is None:state="estimate_required"
        elif d["next_estimate"]>d["remaining_cost"]:state="budget_exhausted"
    return dict(next=state,accept=state=="validated",execute=False,budget_overrun=over)


CASES = [('截断但JSON合法', {}, {'next': 'adjust_output_budget', 'accept': False}), ('拒答不修复', {'terminal': 'refused'}, {'next': 'stop', 'execute': False}), ('调用耗尽', {'requests_used': 2}, {'next': 'budget_exhausted'}), ('正常最后一次成功', {'terminal': 'normal', 'request_cap': 1}, {'next': 'validated', 'accept': True}), ('业务证据不符', {'terminal': 'normal', 'business_valid': False}, {'next': 'obtain_evidence', 'accept': False}), ('缺成本估计', {'next_estimate': None}, {'next': 'estimate_required'}), ('解析尚未验证', {'terminal': 'normal', 'parse_valid': None}, {'next': 'parse'})]


def fixture():
    path = Path(__file__).resolve().parents[1] / "assets" / "example_asset.txt"
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    args = sys.argv[1:]
    if args == ["--test"]:
        for label, change, expected in CASES:
            got = analyze({**fixture(), **change})
            if any(k not in got or got[k] != v for k, v in expected.items()):
                raise AssertionError((label, expected, got))
        print("pass", len(CASES))
        return
    require(args in ([], ["-"]), "用法: example.py [--test|-]")
    data = json.load(sys.stdin) if args else fixture()
    print(json.dumps(analyze(data), ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError) as exc:
        print("输入格式或取值不符，请核对 references/api_reference.md：" + type(exc).__name__, file=sys.stderr)
        sys.exit(2)
