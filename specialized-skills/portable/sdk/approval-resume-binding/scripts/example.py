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
    a,b=d["bound"],d["current"];v=d["decision"];x=d["execution"]
    require(all(isinstance(y,list) and len(y)==3 and all(isinstance(k,str) and k for k in y) for y in [a,b]) and v in ["pending","approved","denied"] and x in ["not_sent","unknown","confirmed"],"审批记录")
    state="verify_effect" if x=="confirmed" else "reconcile" if x=="unknown" else "stop" if v=="denied" else "reapprove" if a!=b else "await" if v=="pending" else "claim_once"
    return dict(next=state,execute=False)


CASES = [('参数变化', {}, {'next': 'reapprove'}), ('已发送未知', {'execution': 'unknown'}, {'next': 'reconcile'}), ('拒绝终止', {'decision': 'denied'}, {'next': 'stop'}), ('一致可认领', {'current': ['request1', 'args1', 'policy1']}, {'next': 'claim_once'})]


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
