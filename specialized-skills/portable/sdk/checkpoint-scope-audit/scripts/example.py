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
    keys=["run","input","code","tool","item"]
    for obj in [d["saved"],d["current"]]:require(isinstance(obj,dict) and set(obj)==set(keys) and all(isinstance(obj[k],str) and obj[k] for k in keys),"身份字段")
    require(type(d["cache_hit"]) is bool,"命中字段")
    changed=[k for k in keys if d["saved"][k]!=d["current"][k]]
    return dict(changed=changed,reusable=not changed,stale_hit=d["cache_hit"] and bool(changed))


CASES = [('输入变化', {}, {'stale_hit': True, 'changed': ['input']}), ('同身份', {'current': {'run': 'r', 'input': 'a', 'code': 'c1', 'tool': 'v1', 'item': 'object-A'}}, {'reusable': True}), ('未用旧值', {'cache_hit': False}, {'stale_hit': False})]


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
