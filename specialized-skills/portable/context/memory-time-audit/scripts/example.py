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
    rows=[];seen=set(); t=d["at"]; require(type(t) is int,"时间")
    for i,s,e,k,v in d["facts"]:
        require(i not in seen and type(e) is int and type(k) is int and (v is None or isinstance(v,str)),"标记")
        seen.add(i)
        if s==d["scope"] and max(e,k)<=t:rows.append((i,e,v))
    if not rows:return dict(state="no_evidence")
    cut=max(r[1] for r in rows); winners=[r for r in rows if r[1]==cut]
    if len({r[2] for r in winners})>1:return dict(state="conflict")
    hit=any(r[0] in d["retrieved"] for r in winners)
    correct=d["answer"]==winners[0][2]
    return dict(state="supported" if correct and hit else "usage_gap" if hit else "unsupported_match" if correct else "retrieval_gap",hit=hit,correct=correct,revoked=winners[0][2] is None)


CASES = [('命中未采用', {}, {'state': 'usage_gap'}), ('命中且用对', {'answer': 'B'}, {'state': 'supported'}), ('未召回', {'retrieved': ['a']}, {'state': 'retrieval_gap'}), ('撤销覆盖', {'facts': [['b', 'p', 2, 3, None]], 'answer': None}, {'state': 'supported', 'revoked': True})]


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
