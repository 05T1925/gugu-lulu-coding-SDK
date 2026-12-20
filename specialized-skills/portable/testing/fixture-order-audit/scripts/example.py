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
    condition=d["condition"];base=d["baseline"];runs=d["runs"]
    require(isinstance(condition,str) and condition and isinstance(base,list) and base and isinstance(runs,list),"批次")
    expected={}
    for key,result in base:
        require(isinstance(key,str) and key and key not in expected and isinstance(result,str) and result,"独跑结果")
        expected[key]=result
    ids=set();seen_orders=set();drifts=[];incomplete=[];incomparable=[];valid=0
    for run in runs:
        require(isinstance(run,dict) and isinstance(run["id"],str) and run["id"] and run["id"] not in ids and isinstance(run["condition"],str) and isinstance(run["sequence"],list),"运行记录")
        ids.add(run["id"]);observed={};order=[]
        for key,value in run["sequence"]:
            require(isinstance(key,str) and key in expected and key not in observed and (value is None or isinstance(value,str) and value),"重复或未知用例")
            order.append(key);observed[key]=value
        if run["condition"]!=condition:incomparable.append(run["id"]);continue
        if set(observed)!=set(expected) or any(v is None for v in observed.values()):incomplete.append(run["id"]);continue
        valid+=1;seen_orders.add(tuple(order))
        for key in order:
            if observed[key]!=expected[key]:drifts.append([run["id"],key])
    adequate=len(seen_orders)>=2
    return dict(state="drift_observed" if drifts else "no_drift_in_observed_orders" if adequate and not incomplete and not incomparable else "insufficient",drifts=drifts,complete_comparable_runs=valid,distinct_orders=len(seen_orders),incomplete=incomplete,incomparable=incomparable,order_diversity=adequate,root_cause_verified=False)


CASES = [('顺序变化', {}, {'state': 'drift_observed', 'drifts': [['ab', 'B']], 'distinct_orders': 2}), ('同结果不同顺序', {'runs': [{'id': 'ab', 'condition': 'env1', 'sequence': [['A', 'ok'], ['B', 'ok']]}, {'id': 'ba', 'condition': 'env1', 'sequence': [['B', 'ok'], ['A', 'ok']]}]}, {'state': 'no_drift_in_observed_orders'}), ('未复现不等于无问题', {'runs': []}, {'state': 'insufficient'}), ('单一顺序', {'runs': [{'id': 'x', 'condition': 'env1', 'sequence': [['A', 'ok'], ['B', 'ok']]}]}, {'state': 'insufficient'}), ('环境不同', {'runs': [{'id': 'x', 'condition': 'env2', 'sequence': [['A', 'ok'], ['B', 'ok']]}]}, {'incomparable': ['x'], 'state': 'insufficient'}), ('缺测', {'runs': [{'id': 'x', 'condition': 'env1', 'sequence': [['A', None], ['B', 'ok']]}]}, {'incomplete': ['x']})]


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
