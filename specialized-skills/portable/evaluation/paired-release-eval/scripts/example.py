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
    req=d["judge"];require(isinstance(req,str) and req,"缺评分器")
    seen=set(); groups={k:[] for k in ["win","loss","tie","stale","missing"]}; blocking=[]
    for i,base,new,rev,critical in d["cases"]:
        require(i not in seen and type(critical) is bool and all(x is None or type(x) is bool for x in (base,new)),"重复或非布尔成绩");seen.add(i)
        k="missing" if base is None or new is None else "stale" if rev!=req else "tie" if base==new else "win" if new else "loss"
        groups[k].append(i)
        if k=="loss" and critical: blocking.append(i)
    n=sum(len(groups[k]) for k in ["win","loss","tie"])
    return dict(counts={k:len(v) for k,v in groups.items()},ids=groups,paired=n,total=len(seen),blocking=blocking,delta_pp=round(100*(len(groups["win"])-len(groups["loss"]))/n,3) if n else None)


CASES = [('持平但关键退化', {}, {'paired': 2, 'blocking': ['a'], 'delta_pp': 0.0}), ('全过期', {'judge': 'v3'}, {'paired': 0, 'delta_pp': None}), ('改善', {'cases': [['c', False, True, 'v2', False]]}, {'delta_pp': 100.0})]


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
