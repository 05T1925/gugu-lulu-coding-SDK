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
    choices=["pass","fail","error","not_run"];seen=set();by={}
    for k,a,b in d["runs"]:
        require(k not in seen and a in choices and b in choices,"检查用例标识与状态"); seen.add(k)
        key="unknown" if a not in choices[:2] or b not in choices[:2] else {("pass","pass"):"stable",("fail","pass"):"reproduced_fix",("pass","fail"):"regression",("fail","fail"):"still_fails"}[(a,b)]
        by.setdefault(key,[]).append(k)
    return dict(groups=by,distinct=len(seen),has_red_green=bool(by.get("reproduced_fix")),regressions=by.get("regression",[]),inconclusive=by.get("unknown",[]))


CASES = [('环境异常', {}, {'inconclusive': ['empty'], 'regressions': ['cancel']}), ('稳定通过', {'runs': [['ok', 'pass', 'pass']]}, {'has_red_green': False}), ('有修复证据', {'runs': [['x', 'fail', 'pass']]}, {'has_red_green': True})]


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
