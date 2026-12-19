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
    families={}; ids=set(); exposed=[]; splits=set()
    for key,group,part,leak in d["cases"]:
        require(key not in ids and group and part in ("dev","holdout") and type(leak) is bool,"样本错误")
        ids.add(key);splits.add(part);families.setdefault(group,set()).add(part)
        if leak:exposed.append(key)
    overlap=sorted(g for g,p in families.items() if len(p)>1)
    return dict(overlap=overlap,exposed=exposed,total=len(ids),partition_clean=len(splits)==2 and not overlap and not exposed)


CASES = [('同源泄漏', {}, {'overlap': ['retry'], 'exposed': ['c']}), ('分组清楚', {'cases': [['a', 'a', 'dev', False], ['b', 'b', 'holdout', False]]}, {'partition_clean': True}), ('没有题', {'cases': []}, {'partition_clean': False})]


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
