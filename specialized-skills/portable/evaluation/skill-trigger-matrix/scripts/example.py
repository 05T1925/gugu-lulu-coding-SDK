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
    t=d["target"]; require(isinstance(t,str) and t not in ("","none","ask"),"目标无效")
    x={k:[] for k in ("tp","fp","fn","tn","missing")}; seen=set()
    for i,w,g in d["cases"]:
        require(i not in seen and isinstance(w,str) and w and (g is None or isinstance(g,str) and g),"样本错误"); seen.add(i)
        k="missing" if g is None else ("tp" if w==t else "fp") if g==t else ("fn" if w==t else "tn")
        x[k].append(i)
    def ratio(k):
        a=len(x["tp"]); den=a+len(x[k]); return round(a/den,5) if den else None
    return dict(**x,precision=ratio("fp"),recall=ratio("fn"),total=len(seen))


CASES = [('近义误选', {}, {'precision': 0.5, 'recall': 0.5, 'fp': ['n1']}), ('无预测', {'cases': [['a', 'test', None]]}, {'precision': None, 'recall': None}), ('正确触发', {'cases': [['a', 'test', 'test']]}, {'recall': 1.0})]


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
