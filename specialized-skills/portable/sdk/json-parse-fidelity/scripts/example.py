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
    from decimal import Decimal
    require(all(isinstance(d[k],str) and len(d[k])<=100000 for k in ["source","candidate"]),"文本类型或长度")
    def pairs(items):
        obj={}
        for k,v in items:
            if k in obj:raise ValueError("duplicate")
            obj[k]=v
        return obj
    def invalid_constant(value):raise ValueError("nonfinite")
    def parse(s):return json.loads(s,parse_float=Decimal,parse_int=Decimal,parse_constant=invalid_constant,object_pairs_hook=pairs)
    try:a=parse(d["source"])
    except (ValueError,RecursionError):return dict(state="source_invalid",paths=[])
    try:b=parse(d["candidate"])
    except (ValueError,RecursionError):return dict(state="candidate_invalid",paths=[])
    paths=[]
    def compare(x,y,path,depth):
        require(depth<=64,"深度超限")
        if len(paths)>=20:return
        if type(x) is not type(y):paths.append(path);return
        if isinstance(x,dict):
            for key in sorted(set(x)|set(y)):
                p=path+"/"+key.replace("~","~0").replace("/","~1")
                if key not in x or key not in y:paths.append(p)
                else:compare(x[key],y[key],p,depth+1)
                if len(paths)>=20:return
        elif isinstance(x,list):
            if len(x)!=len(y):paths.append(path);return
            for i,(v,w) in enumerate(zip(x,y)):
                compare(v,w,path+"/"+str(i),depth+1)
                if len(paths)>=20:return
        elif x!=y:paths.append(path)
    compare(a,b,"",0)
    return dict(state="changed" if paths else "unchanged",paths=paths,details_capped=len(paths)>=20)


CASES = [('标点被删除', {}, {'state': 'changed', 'paths': ['/label']}), ('空白不影响语义', {'source': '{"a":1}', 'candidate': ' { "a": 1.0 } '}, {'state': 'unchanged'}), ('重复键', {'candidate': '{"a":1,"a":2}'}, {'state': 'candidate_invalid'}), ('顶层标量', {'source': 'true', 'candidate': '1'}, {'state': 'changed', 'paths': ['']}), ('大整数变化', {'source': '9007199254740993', 'candidate': '9007199254740992'}, {'state': 'changed'}), ('拒绝非有限数', {'source': 'NaN'}, {'state': 'source_invalid'})]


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
