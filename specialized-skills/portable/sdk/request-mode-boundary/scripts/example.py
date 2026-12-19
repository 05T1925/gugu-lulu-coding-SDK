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
    mode=d["mode"];fields=d["fields"]
    require(mode in ["managed","custom"] and isinstance(fields,list) and len(set(fields))==len(fields) and all(type(d[k]) is bool or d[k] is None for k in ["enabled","authorized","available"]),"请求格式")
    needed={"managed":{"template"},"custom":{"point","prompt"}}[mode]
    allowed=needed|({"template_version"} if mode=="managed" else set())
    require(d["revision"] and d["current"],"修订缺失")
    return dict(missing=sorted(needed-set(fields)),unexpected=sorted(set(fields)-allowed),revision_conflict=d["revision"]!=d["current"],ready=needed<=set(fields)<=allowed and d["revision"]==d["current"] and all(d[k] is True for k in ["enabled","authorized","available"]))


CASES = [('混传', {}, {'unexpected': ['prompt'], 'revision_conflict': True, 'ready': False}), ('可请求', {'fields': ['template'], 'current': 'r1', 'authorized': True, 'available': True}, {'ready': True}), ('缺参数', {'mode': 'custom', 'fields': ['point']}, {'missing': ['prompt']})]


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
