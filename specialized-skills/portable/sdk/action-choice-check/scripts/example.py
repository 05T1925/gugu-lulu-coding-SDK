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
    r=d["receipt"];choice=d["choice"]; options=d["options"]
    require(r in ("none","unknown","confirmed","failed") and d["observed"] and d["selected_at"] and isinstance(options,dict) and all(v in ("read","write") for v in options.values()),"合同错误")
    if r!="none":return dict(next={"unknown":"reconcile","confirmed":"verify_effect","failed":"inspect_failure"}[r],execute=False)
    if d["observed"]!=d["selected_at"]:return dict(next="observe_again",execute=False)
    if choice not in options:return dict(next="invalid_choice",execute=False)
    return dict(next="approval_needed" if options[choice]=="write" else "read_candidate",execute=False)


CASES = [('未知优先', {}, {'next': 'reconcile', 'execute': False}), ('过期快照', {'receipt': 'none', 'selected_at': 'r1'}, {'next': 'observe_again'}), ('写动作', {'receipt': 'none'}, {'next': 'approval_needed'}), ('不存在', {'receipt': 'none', 'choice': 'other'}, {'next': 'invalid_choice'})]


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
