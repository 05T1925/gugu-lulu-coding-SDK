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
    require(isinstance(d["profile"],str) and d["profile"] and type(d["boolean_schemas"]) is bool,"档案标识")
    for key in ["supported","annotations"]:require(isinstance(d[key],list) and all(isinstance(x,str) and x for x in d[key]) and len(d[key])==len(set(d[key])),"关键字清单")
    known=set(d["supported"])|set(d["annotations"]); issues=[];nodes=0
    maps={"properties","patternProperties","$defs","definitions","dependentSchemas"}
    arrays={"allOf","anyOf","oneOf","prefixItems"}
    single={"items","additionalProperties","additionalItems","not","if","then","else","contains","propertyNames","unevaluatedItems","unevaluatedProperties"}
    def esc(x):return x.replace("~","~0").replace("/","~1")
    def walk(schema,path,depth):
        nonlocal nodes
        require(depth<=64 and (isinstance(schema,dict) or type(schema) is bool),"Schema节点或深度")
        nodes+=1
        if type(schema) is bool:
            if not d["boolean_schemas"]:issues.append({"path":path,"keyword":"$boolean"})
            return
        for key,value in schema.items():
            p=path+"/"+esc(key)
            if key not in known:issues.append({"path":p,"keyword":key})
            if key in maps:
                require(isinstance(value,dict),"Schema映射")
                for name,child in value.items():walk(child,p+"/"+esc(name),depth+1)
            elif key in arrays or key=="items" and isinstance(value,list):
                require(isinstance(value,list),"Schema数组")
                for i,child in enumerate(value):walk(child,p+"/"+str(i),depth+1)
            elif key in single:
                if type(value) is bool and key in ["additionalProperties","additionalItems"]:continue
                walk(value,p,depth+1)
    walk(d["schema"],"",0)
    return dict(profile=d["profile"],keyword_coverage=not issues,issues=issues,nodes=nodes,full_compatibility_verified=False)


CASES = [('遗漏约束', {}, {'keyword_coverage': False, 'issues': [{'path': '/properties/name/minLength', 'keyword': 'minLength'}]}), ('普通字段不误报', {'schema': {'type': 'object', 'properties': {'minLength': {'type': 'string'}}}}, {'keyword_coverage': True}), ('枚举值不遍历', {'schema': {'type': 'string', 'enum': [{'unknown': 1}]}, 'supported': ['type', 'enum']}, {'keyword_coverage': True}), ('声明足够', {'supported': ['type', 'properties', 'required', 'additionalProperties', 'items', 'minLength']}, {'keyword_coverage': True}), ('布尔Schema', {'schema': False, 'boolean_schemas': False}, {'issues': [{'path': '', 'keyword': '$boolean'}]})]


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
