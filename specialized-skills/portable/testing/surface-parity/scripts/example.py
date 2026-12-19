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
    b=d["builds"]; cases=d["scenarios"];known={};require(b and cases and len(cases)==len(set(cases)) and d["dataset"] and all(b.values()),"矩阵为空")
    for c,p,v,f,ok in d["rows"]:
        require((c,p) not in known and c in cases and p in b and (ok is None or type(ok) is bool),"未知或重复单元")
        known[c,p]="stale" if v!=b[p] or f!=d["dataset"] else "unknown" if ok is None else "pass" if ok else "fail"
    invalid=[[c,p,known.get((c,p),"missing")] for c in cases for p in b if known.get((c,p))!="pass"]
    return dict(total=len(b)*len(cases),gaps=invalid,all_observed_pass=not invalid)


CASES = [('三种缺口', {}, {'gaps': [['retry', 'device', 'stale'], ['empty', 'web', 'fail'], ['empty', 'device', 'missing']]}), ('完整', {'builds': {'web': 'w2'}, 'scenarios': ['retry'], 'rows': [['retry', 'web', 'w2', 'f1', True]]}, {'all_observed_pass': True}), ('无记录', {'rows': []}, {'all_observed_pass': False})]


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
