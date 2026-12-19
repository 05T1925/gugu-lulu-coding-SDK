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
    cap,budget,idle=d["limits"]; require(all(type(x) is int and x>0 for x in (cap,budget,idle)),"预算无效")
    seen=set(); dry=spent=n=0; stop="open"
    for ids,cost,enough in d["rounds"]:
        require(type(cost) is int and cost>=0 and type(enough) is bool,"记录无效")
        n+=1;spent+=cost
        if ids is None:stop="unavailable";break
        require(isinstance(ids,list),"缺证据清单")
        dry=0 if set(ids)-seen else dry+1;seen.update(ids)
        if spent>=budget:stop="budget"
        elif enough and seen:stop="supported"
        elif dry>=idle:stop="stagnant"
        elif n>=cap:stop="round_cap"
        if stop!="open":break
    return dict(stop=stop,processed=n,extra=len(d["rounds"])-n,unique=len(seen),cost=spent)


CASES = [('停滞', {}, {'stop': 'stagnant', 'extra': 1}), ('不可用', {'rounds': [[None, 2, False]]}, {'stop': 'unavailable'}), ('单轮超额', {'limits': [1, 4, 1]}, {'stop': 'budget'}), ('证据齐', {'rounds': [[['q'], 1, True]]}, {'stop': 'supported'})]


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
