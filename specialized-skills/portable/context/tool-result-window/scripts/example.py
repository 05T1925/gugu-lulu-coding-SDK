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
    rows=d["rows"];fields=d["fields"]
    require(isinstance(rows,list) and isinstance(fields,list) and fields and all(isinstance(k,str) and k for k in fields) and len(fields)==len(set(fields)),"列表和字段")
    require(all(type(d[k]) is int and d[k]>0 for k in ["max_rows","max_bytes"]),"预算")
    require(d["total"] is None or type(d["total"]) is int and d["total"]>=len(rows),"总条数")
    require(d["status"] in ["ok","partial","error"] and isinstance(d["raw_ref"],str) and d["raw_ref"] and (d["next_cursor"] is None or isinstance(d["next_cursor"],str) and d["next_cursor"]),"元信息")
    ids=set(); project=[]
    for row in rows:
        require(isinstance(row,dict) and isinstance(row.get("id"),str) and row["id"] and row["id"] not in ids and all(k in row for k in fields),"行缺字段或编号重复")
        ids.add(row["id"]);project.append({k:row[k] for k in dict.fromkeys(["id"]+fields)})
    def size(x):return len(json.dumps(x,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode("utf-8"))
    payload={"status":d["status"],"page_count":len(rows),"total":d["total"],"next_cursor":d["next_cursor"],"raw_ref":d["raw_ref"],"truncated":bool(rows),"sample":[]}
    base=size(payload)
    if base>d["max_bytes"]:return dict(state="metadata_over_budget",required_bytes=base,payload=None)
    for row in project[:d["max_rows"]]:
        trial={**payload,"sample":payload["sample"]+[row]};trial["truncated"]=len(trial["sample"])<len(rows)
        if size(trial)>d["max_bytes"]:break
        payload=trial
    return dict(state="projected",payload=payload,payload_utf8_bytes=size(payload),shown=len(payload["sample"]))


CASES = [('保留分页', {}, {'state': 'projected', 'shown': 1}), ('元数据超额', {'max_bytes': 1}, {'state': 'metadata_over_budget', 'payload': None}), ('空结果', {'rows': [], 'next_cursor': None, 'total': 0, 'status': 'ok'}, {'shown': 0}), ('全部展示', {'max_rows': 9}, {'shown': 3}), ('多字节', {'rows': [{'id': '中文', 'state': '失败'}], 'total': 1}, {'shown': 1})]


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
