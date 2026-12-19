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
    values={}; dup=set(); conflicts=set();old=foreign=0
    pos=d["after"]; require(type(pos) is int and pos>=0 and d["stream"],"游标")
    for s,n,h in d["events"]:
        require(type(n) is int and n>0 and isinstance(h,str) and h,"无效帧")
        if s!=d["stream"]:foreign+=1;continue
        if n<=pos:old+=1;continue
        if n in values:
            if values[n]!=h:conflicts.add(n)
            else:dup.add(n)
        else:values[n]=h
    while pos+1 in values and pos+1 not in conflicts:pos+=1
    return dict(safe_after=pos,first_gap=pos+1 if values and max(values)>pos and pos+1 not in conflicts else None,duplicates=sorted(dup),conflicts=sorted(conflicts),foreign=foreign,old=old)


CASES = [('断帧', {}, {'safe_after': 3, 'first_gap': 4, 'duplicates': [3]}), ('乱序填洞', {'events': [['x', 4, 'q'], ['x', 3, 'h']]}, {'safe_after': 4}), ('冲突', {'events': [['x', 3, 'p'], ['x', 3, 'q']]}, {'safe_after': 2, 'conflicts': [3]})]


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
