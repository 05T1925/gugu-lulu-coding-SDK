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
    from itertools import zip_longest
    a,b=d["expected"],d["observed"]
    require(type(d["complete"]) is bool and all(isinstance(x,list) and all(isinstance(v,str) and v for v in x) for x in (a,b)) and a,"序列无效")
    for i,(x,y) in enumerate(zip_longest(a,b)):
        if x!=y:
            kind="incomplete" if y is None and not d["complete"] else "missing" if y is None else "extra" if x is None else "different"
            return dict(status=kind, index=i, expected=x, observed=y, previous=a[i-1] if i else None)
    return dict(status="aligned" if d["complete"] else "incomplete",prefix=len(a))


CASES = [('选错对象', {}, {'index': 1, 'status': 'different'}), ('日志截断', {'observed': ['load:v2'], 'complete': False}, {'status': 'incomplete'}), ('完全一致', {'expected': ['ok'], 'observed': ['ok']}, {'status': 'aligned'})]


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
