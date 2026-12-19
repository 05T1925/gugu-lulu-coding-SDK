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
    from xml.etree import ElementTree as tree
    goals=d["goals"]
    require(isinstance(goals,list) and goals and len(goals)==len(set(goals)) and all(isinstance(x,str) and x.isprintable() and len(x)<=20 for x in goals),"行为编号无效")
    order=["spec","code","test"];proof={g:{s:[] for s in order} for g in goals};orphans=[];unchecked=[]
    for g,stage,ref,read in d["facts"]:
        require(stage in order and type(read) is bool and isinstance(ref,str) and ref,"证据无效")
        if not read:unchecked.append(ref)
        elif g not in proof:orphans.append(ref)
        elif ref not in proof[g][stage]:proof[g][stage].append(ref)
    svg=tree.Element("svg",xmlns="http://www.w3.org/2000/svg",viewBox=f"0 0 720 {len(goals)*44+30}")
    tree.SubElement(svg,"title").text="Evidence matrix"
    tree.SubElement(svg,"rect",width="100%",height="100%",fill="white")
    for i,g in enumerate(goals):
        y=str(35+i*44);tree.SubElement(svg,"text",x="12",y=y,style="font-size:14px").text=g
        for j,k in enumerate(order):
            count=len(proof[g][k]);label=k+": "+(str(count) if count else "?")
            tree.SubElement(svg,"text",x=str(325+118*j),y=y,fill="#08644c" if count else "#9b490e").text=label
    return dict(proof=proof,unverified=unchecked,unowned=orphans,without_tests=[k for k in goals if not proof[k]["test"]],svg=tree.tostring(svg,encoding="unicode"))


CASES = [('只有计划', {}, {'without_tests': ['cancel'], 'unverified': ['B:8'], 'unowned': ['C:2']}), ('空证据', {'facts': []}, {'without_tests': ['retry', 'cancel']}), ('读过测试', {'goals': ['retry']}, {'without_tests': []})]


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
