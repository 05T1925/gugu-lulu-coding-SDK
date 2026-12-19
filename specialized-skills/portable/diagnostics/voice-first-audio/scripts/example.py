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
    from math import ceil
    from collections import Counter
    parts=[]; bad=[]; late=[]; states=Counter()
    for i,(state,t,a,p,c) in enumerate(d["rows"]):
        require(state in ("ok","cancel","error") and all(x is None or type(x) is int and x>=0 for x in [t,a,p,c]),"事件无效")
        states[state]+=1
        if c is not None and p is not None and p>c:late.append(i)
        if state!="ok":continue
        if None in [t,a,p] or not t<=a<=p or c is not None:bad.append(i);continue
        parts.append((t,a-t,p-a,p))
    return dict(states=dict(states),valid=len(parts),late=late,excluded=bad,p95_ms=[sorted(x)[ceil(.95*len(x))-1] for x in zip(*parts)] if parts else None)


CASES = [('迟播与时序反转', {}, {'late': [1], 'valid': 1, 'excluded': [3]}), ('无成功', {'rows': []}, {'p95_ms': None}), ('分段', {'rows': [['ok', 3, 9, 15, None]]}, {'p95_ms': [3, 6, 6, 15]})]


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
