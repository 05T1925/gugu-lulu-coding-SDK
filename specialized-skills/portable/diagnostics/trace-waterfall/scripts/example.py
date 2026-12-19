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
    spans=[]; pending=[]; seen=set()
    for k,s,e in d["spans"]:
        require(isinstance(k,str) and k and k not in seen and type(s) is int and s>=0,"检查标识与时间")
        seen.add(k)
        if e is None: pending.append(k); continue
        require(type(e) is int and e>=s,"结束早于开始")
        spans.append((s,e))
    if not spans:return dict(busy_ms=None,pending=pending,work_ms=None)
    spans.sort(); end=spans[0][0]; busy=0; work=0
    for s,e in spans:
        busy+=max(0,e-max(s,end));work+=e-s;end=max(end,e)
    return dict(busy_ms=busy,work_ms=work,overlap_extra_ms=work-busy,visible_gap_ms=end-spans[0][0]-busy,pending=pending)


CASES = [('重叠', {}, {'busy_ms': 110, 'work_ms': 160, 'pending': ['c']}), ('无结束', {'spans': [['x', 1, None]]}, {'busy_ms': None}), ('嵌套', {'spans': [['p', 0, 40], ['q', 1, 9], ['r', 42, 45]]}, {'visible_gap_ms': 2, 'busy_ms': 43})]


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
