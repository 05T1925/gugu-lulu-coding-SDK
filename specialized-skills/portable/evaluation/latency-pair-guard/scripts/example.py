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
    from statistics import median
    from math import isfinite
    seen=set(); excluded=[]; bad=[]; changes=[];minimum=d["minimum"]
    require(type(minimum) is int and minimum>0,"样本数")
    for key,a,b,same,passes in d["pairs"]:
        require(key not in seen and type(same) is bool and (passes is None or type(passes) is bool),"样本")
        seen.add(key)
        if passes is False:bad.append(key)
        if not same or passes is not True or not all(type(x) in (int,float) and isfinite(x) and x>=0 for x in (a,b)):excluded.append(key);continue
        changes.append(a-b)
    status="guard_failed" if bad else "insufficient" if len(changes)<minimum else "review_exclusions" if excluded else "comparable"
    return dict(status=status,excluded=excluded,failures=bad,valid=len(changes),total=len(seen),median_saved_ms=median(changes) if changes else None)


CASES = [('删功能不能换速度', {}, {'status': 'guard_failed', 'median_saved_ms': 22.5}), ('少样本', {'pairs': []}, {'status': 'insufficient'}), ('可比但更慢', {'minimum': 1, 'pairs': [['t', 8, 10, True, True]]}, {'status': 'comparable', 'median_saved_ms': -2})]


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
