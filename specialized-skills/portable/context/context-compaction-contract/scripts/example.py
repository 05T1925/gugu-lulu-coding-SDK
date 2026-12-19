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
    required=d["required"]; before=d["before"];after=d["after"]; t=d["tokens"]
    require(isinstance(required,list) and required and all(isinstance(x,str) and x for x in required) and len(required)==len(set(required)),"必须事实编号")
    for view in [before,after]:
        require(isinstance(view,dict) and all(isinstance(view[k],str) and view[k] for k in ["scope","revision"]) and isinstance(view["facts"],dict) and all(isinstance(k,str) and k and isinstance(v,str) and v for k,v in view["facts"].items()),"工作视图")
        require(isinstance(view["pending"],list) and all(isinstance(x,str) and x for x in view["pending"]) and len(view["pending"])==len(set(view["pending"])),"待回执编号")
    require(all(k in before["facts"] for k in required),"源清单缺事实")
    require(set(t)=={"before","after","fixed","output","margin","window"} and all(type(v) is int and v>=0 for v in t.values()) and t["window"]>0,"计数")
    missing=[k for k in required if k not in after["facts"]]
    changed=[k for k in required if k in after["facts"] and before["facts"][k]!=after["facts"][k]]
    lost=sorted(set(before["pending"])-set(after["pending"])); invented=sorted(set(after["pending"])-set(before["pending"]))
    scope=any(before[k]!=after[k] for k in ["scope","revision"])
    used=t["after"]+t["fixed"]+t["output"]+t["margin"]
    shrinks=t["after"]<t["before"]
    return dict(accept=not (missing or changed or lost or invented or scope) and shrinks and used<=t["window"],missing=missing,changed=changed,lost_pending=lost,invented_pending=invented,scope_changed=scope,shrinks=shrinks,total_reserved=used,within_budget=used<=t["window"])


CASES = [('否决弱化', {}, {'accept': False, 'changed': ['ban'], 'lost_pending': ['call1']}), ('完整保留', {'after': {'scope': 'task1', 'revision': 'v2', 'facts': {'ban': '不要使用方案A', 'target': '只改测试环境'}, 'pending': ['call1']}}, {'accept': True}), ('总窗口超限', {'tokens': {'before': 1000, 'after': 200, 'fixed': 100, 'output': 100, 'margin': 50, 'window': 400}}, {'within_budget': False}), ('没有缩小', {'tokens': {'before': 200, 'after': 200, 'fixed': 0, 'output': 0, 'margin': 0, 'window': 500}}, {'shrinks': False}), ('只丢字段', {'after': {'scope': 'task1', 'revision': 'v2', 'facts': {'ban': '不要使用方案A'}, 'pending': ['call1']}}, {'missing': ['target']})]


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
