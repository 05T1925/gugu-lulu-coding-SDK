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
    for k in ["snapshot","catalog_revision","choice"]:require(isinstance(d[k],str) and d[k],"身份缺失")
    cat=d["catalog"];found=d["discovered"];loaded=d["loaded"];choice=d["choice"]
    require(isinstance(cat,dict) and isinstance(loaded,dict) and isinstance(found,list) and all(isinstance(x,str) and x for x in found) and len(found)==len(set(found)),"目录格式")
    require(all(isinstance(k,str) and k and isinstance(v,str) and v for k,v in loaded.items()),"加载版本")
    for name,entry in cat.items():require(isinstance(name,str) and name and isinstance(entry,dict) and isinstance(entry.get("version"),str) and entry["version"] and type(entry.get("authorized")) is bool,"当前目录")
    if choice not in cat:state="unavailable"
    elif not cat[choice]["authorized"]:state="denied"
    elif d["snapshot"]!=d["catalog_revision"]:state="refresh_catalog"
    elif choice not in found:state="discover"
    elif choice not in loaded:state="load_schema"
    elif loaded[choice]!=cat[choice]["version"]:state="reload_schema"
    else:state="validate_arguments"
    return dict(next=state,execute=False)


CASES = [('先刷新目录', {}, {'next': 'refresh_catalog'}), ('旧定义', {'snapshot': 'catalog2'}, {'next': 'reload_schema'}), ('未加载', {'snapshot': 'catalog2', 'loaded': {}}, {'next': 'load_schema'}), ('最新定义', {'snapshot': 'catalog2', 'loaded': {'app.lookup': 'v2'}}, {'next': 'validate_arguments', 'execute': False}), ('权限变化', {'catalog': {'app.lookup': {'version': 'v2', 'authorized': False}}}, {'next': 'denied'}), ('未发现', {'snapshot': 'catalog2', 'discovered': []}, {'next': 'discover'})]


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
