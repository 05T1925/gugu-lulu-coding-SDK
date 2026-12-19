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
    w=d["writers"];require(isinstance(w,list) and len(w)==len(set(w)) and all(isinstance(x,str) and x for x in w) and type(d["ready"]) is bool and d["receipt"] in ["queued","delivered","claimed"],"交接字段")
    issues=[]
    if d["revision"]!=d["loaded_revision"]:issues.append("revision")
    if not d["ready"]:issues.append("environment")
    if len(w)>1:issues.append("multiple_writers")
    if not d["claim"] or w!=[d["claim"]]:issues.append("owner")
    if d["receipt"]!="claimed":issues.append("not_claimed")
    return dict(ready=not issues,issues=issues)


CASES = [('双写', {}, {'ready': False}), ('明确接班', {'writers': ['B'], 'receipt': 'claimed'}, {'ready': True}), ('旧版本', {'loaded_revision': 'v1'}, {'issues': ['revision', 'multiple_writers', 'owner', 'not_claimed']})]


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
