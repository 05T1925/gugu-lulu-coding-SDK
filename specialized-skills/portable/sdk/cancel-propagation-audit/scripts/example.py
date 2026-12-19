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
    c,s,e,w=[d[k] for k in ["cancel_at","start_at","settled_at","wait_timeout"]]
    require(all(v is None or type(v) is int and v>=0 for v in [c,s,e,w]) and type(d["remote_cancel"]) is bool,"时间或回执格式")
    require(e is None or s is not None and e>=s,"结束缺少开始")
    return dict(started_after_cancel=c is not None and s is not None and c<=s,late_completion=w is not None and e is not None and e>w,termination_proven=d["remote_cancel"],must_reconcile=s is not None and not d["remote_cancel"] and (c is not None or w is not None))


CASES = [('预取消仍启动', {}, {'started_after_cancel': True, 'late_completion': True}), ('未启动', {'start_at': None, 'settled_at': None}, {'must_reconcile': False}), ('底层确认', {'remote_cancel': True}, {'termination_proven': True, 'must_reconcile': False})]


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
