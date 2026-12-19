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
    from collections import defaultdict,deque
    g=defaultdict(set);found={};wanted=set(d["changed"]); entries=set(d["entry"])
    require(entries and wanted,"缺变更或入口")
    for x,y in d["edges"]:g[x].add(y)
    for e in sorted(entries):
        q=deque([[e]]);seen={e};hits=[]
        while q:
            path=q.popleft();x=path[-1]
            if x in wanted:hits.append(path)
            for y in sorted(g[x]-seen):seen.add(y);q.append(path+[y])
        if hits:found[e]=hits
    return dict(paths=found,unknown=sorted(entries-set(found)),unreached=sorted(wanted-{p[-1] for paths in found.values() for p in paths}))


CASES = [('图有回边', {}, {'paths': {'home': [['home', 'service', 'decode']]}, 'unknown': ['job']}), ('缺边', {'edges': []}, {'unreached': ['decode']}), ('自身变化', {'changed': ['job']}, {'paths': {'job': [['job']]}})]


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
