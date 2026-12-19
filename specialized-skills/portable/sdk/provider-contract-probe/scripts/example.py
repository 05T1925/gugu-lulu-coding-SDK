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
    caps=d["capabilities"];require(isinstance(caps,dict) and all(type(v) is bool or v is None for v in caps.values()),"声明不符")
    required=set(d["required"]); problems=[]; calls=[]; end=None; chars=0
    for i,(kind,value) in enumerate(d["events"]):
        if end is not None:problems.append([i,"after_end"]);continue
        if kind=="text_delta":require(isinstance(value,str),"文本类型");chars+=len(value)
        elif kind=="tool_call":
            required.add("tools")
            if not isinstance(value,str) or not value or value in calls:problems.append([i,"call_id"])
            else:calls.append(value)
        elif kind=="end":
            if value not in ["stop","tool_calls","length"]:problems.append([i,"reason"])
            end=value
        elif kind not in ("usage","thinking_delta"):problems.append([i,"unknown_kind"])
    if end is None:problems.append([None,"missing_end"])
    if end in ("stop","tool_calls") and bool(calls)!=(end=="tool_calls"):problems.append([None,"call_end_mismatch"])
    blocked=sorted(k for k in required if caps.get(k) is not True)
    return dict(ok=not blocked and not problems,blocked=blocked,issues=problems,chars=chars,call_count=len(calls),end=end)


CASES = [('正确闭合', {}, {'ok': True}), ('能力未知', {'capabilities': {}}, {'blocked': ['tools'], 'ok': False}), ('缺尾帧', {'events': []}, {'ok': False}), ('终态后写', {'events': [['end', 'stop'], ['text_delta', 'x']]}, {'issues': [[1, 'after_end']]})]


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
