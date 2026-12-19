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
    from graphlib import TopologicalSorter,CycleError
    from collections import Counter
    nodes={}; owners=Counter();writes={};expected=set(d["accept"])
    require(expected and len(expected)==len(d["accept"]),"缺验收或重复")
    for key,needs,targets,cases in d["tasks"]:
        require(key not in nodes and all(isinstance(x,list) for x in [needs,targets,cases]),"任务无效")
        nodes[key]=set(needs);writes[key]=set(targets);owners.update(cases)
    unknown=sorted(set().union(*nodes.values())-set(nodes))
    if unknown:return dict(status="unknown_dependency",missing=unknown)
    try:
        ordered=list(TopologicalSorter(nodes).static_order())
    except CycleError:return dict(status="cycle")
    level={}; ancestors={}; clash=[]
    for k in ordered:
        level[k]=max([level[b]+1 for b in nodes[k]] or [0]);ancestors[k]=nodes[k].union(*(ancestors[b] for b in nodes[k]))
        for b in sorted(ancestors):
            if k!=b and b not in ancestors[k] and writes[k]&writes[b]:clash.append([b,k,sorted(writes[k]&writes[b])])
    mis=sorted(x for x in expected|set(owners) if owners[x]!=1 or x not in expected)
    return dict(status="revise" if clash or mis else "ready",levels=level,conflicts=clash,unowned_or_duplicate=mis)


CASES = [('抢写', {}, {'status': 'revise'}), ('排序后通过', {'tasks': [['a', [], ['x'], ['UI']], ['b', ['a'], ['x'], ['RPC']]]}, {'status': 'ready'}), ('自环', {'tasks': [['a', ['a'], [], []]]}, {'status': 'cycle'}), ('未知依赖', {'tasks': [['a', ['x'], [], []]]}, {'status': 'unknown_dependency'})]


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
