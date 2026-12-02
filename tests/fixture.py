"""测试用的最小物料仓：现造，不读本仓 packages/ 下的真实物料（真实物料变了不该让测试变红）。"""

from __future__ import annotations

import json
from pathlib import Path

from tests.helpers import write

TAGS = {
    "version": 1,
    "dimensions": {
        "activity": {"title": "工作", "values": {"implement": {"title": "", "when": ""},
                                                "verify": {"title": "", "when": ""}}},
        "purpose": {"title": "用途", "values": {"general": {"title": "", "when": ""}, "index": {"title": "", "when": ""}}},
    },
}

META = "metadata:\n  activity: [implement]\n  purpose: [general]\n"


def skill(name: str, visibility: str = "visible", extra: str = "", body: str = "正文\n") -> str:
    return (f"---\nname: {name}\ndescription: 演示 Skill {name}，在写测试需要一个合法样例的时候使用。\n"
            f"defaultVisibility: {visibility}\n{extra}{META}---\n{body}")


def rule(rule_id: str, level: str = "must", extra: str = "", visibility: str = "visible") -> str:
    return (f"---\nid: {rule_id}\nlevel: {level}\ndescription: 规则 {rule_id}，在演示规则选择的时候读它。\n"
            f"defaultVisibility: {visibility}\n{extra}{META}---\n# {rule_id}\n\n正文\n")


def doc(visibility: str = "visible") -> str:
    return (f"---\ndescription: 演示文档，在需要了解背景资料和术语约定的时候读它。\ndefaultVisibility: {visibility}\n"
            f"{META}---\n# 文档\n")


def build(root: Path, default: dict | None = None) -> Path:
    write(root, "spec/tags.json", json.dumps(TAGS))
    write(root, "packages/alpha/package-info.json",
          json.dumps({"name": "Alpha", "description": "演示包 alpha，测试投影和选择的时候用。"}))
    write(root, "packages/alpha/AGENTS.md", "# Alpha 包说明\n\n- 一条约定\n")
    write(root, "packages/alpha/preferences.json", json.dumps({
        "git.autoPush": {"type": "boolean", "default": False, "description": "是否自动推送"},
        "mode.style": {"type": "enum", "default": "a", "description": "风格",
                       "options": {"a": "选项 A", "b": "选项 B"}},
    }))
    write(root, "packages/alpha/skills/one/SKILL.md", skill("one"))
    write(root, "packages/alpha/skills/one/references/ref.md", "参考\n")
    write(root, "packages/alpha/skills/two/SKILL.md", skill("two", "searchable"))
    write(root, "packages/alpha/rules/always.md", rule("always-rule", extra="always: true\nverification: [always-ok]\n"))
    write(root, "packages/alpha/rules/http.md",
          rule("http-rule", extra="when:\n  operations: [call-external]\nrequires: [base-rule]\nverification: [timeout]\n"))
    write(root, "packages/alpha/rules/base.md", rule("base-rule", "should", visibility="searchable"))
    write(root, "packages/alpha/rules/java.md",
          rule("java-rule", "should", extra="when:\n  languages: [java]\n  operations: [code-change]\n"))
    write(root, "packages/alpha/docs/guide.md", doc())
    write(root, "packages/alpha/docs/topic/index.md", doc())
    write(root, "packages/alpha/docs/topic/part.md", "# 子页\n")
    write(root, "packages/alpha/docs/README.md", "# 导航\n")
    write(root, "packages/beta/package-info.json",
          json.dumps({"name": "Beta", "description": "演示包 beta，测试同名 Skill 的时候用。"}))
    write(root, "packages/beta/skills/one/SKILL.md", skill("one"))
    write(root, "wskill.config.json", json.dumps(default if default is not None else
                                                  {"version": 1, "harness": {"packages": {"alpha": {"include": True}}}}))
    return root
