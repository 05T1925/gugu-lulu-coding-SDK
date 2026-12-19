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
    from collections import Counter
    limit=d["limit"];budget=d["total_budget"];require(type(limit) is int and limit>0 and type(budget) is int and budget>0,"限额")
    changes=Counter();over=[];late=[];seen=set()
    for key,q,s,e in d["rows"]:
        require(key not in seen and all(type(v) is int for v in [q,s,e]) and 0<=q<=s<=e,"跨度")
        seen.add(key)
        if e>s:changes[s]+=1;changes[e]-=1
        if e-q>budget:over.append(key)
        if s-q>=budget:late.append(key)
    active=peak=0
    for t in sorted(changes):active+=changes[t];peak=max(peak,active)
    return dict(peak=peak,limit_exceeded=peak>limit,over_deadline=over,started_too_late=late)


CASES = [('资源超载', {}, {'peak': 2, 'limit_exceeded': True, 'over_deadline': ['b']}), ('衔接不重叠', {'rows': [['a', 0, 0, 5], ['b', 0, 5, 10]]}, {'peak': 1, 'limit_exceeded': False}), ('排队过时', {'rows': [['b', 0, 11, 12]]}, {'started_too_late': ['b']})]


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
