import json
import unittest

from tests import fixture
from tests.helpers import TempRepo, run_cli, write
from wskill import materials


def codes(library):
    return sorted((d.code, d.level) for d in library.diagnostics)


class LibraryTest(unittest.TestCase):
    def test_fixture_scans_all_kinds(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            library = materials.load_library(root)
            kinds = sorted((m.kind, m.package, m.key) for m in library.materials)
            self.assertIn(("agents-md", "alpha", "AGENTS"), kinds)
            self.assertIn(("doc", "alpha", "guide"), kinds)
            self.assertIn(("doc", "alpha", "topic"), kinds)
            self.assertNotIn(("doc", "alpha", "README"), kinds)
            self.assertNotIn(("doc", "alpha", "topic/part"), kinds)
            topic = library.find("doc", "alpha", "topic")
            self.assertEqual(len(topic.files), 2)
            self.assertEqual(set(library.packages), {"alpha", "beta"})
            self.assertEqual(sorted(library.packages["alpha"].preferences), ["git.autoPush", "mode.style"])
            self.assertEqual(codes(library), [("SKILL_NAME_DUP", "error")])

    def test_metadata_rules(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            bad = [
                ("missing", "", "METADATA_MISSING"),
                ("unknown-value", "metadata:\n  activity: [cook]\n  purpose: [general]\n", "METADATA_VALUE"),
                ("any-mixed", "metadata:\n  activity: [any, verify]\n  purpose: [general]\n", "METADATA_ANY"),
                ("purpose-any", "metadata:\n  activity: [any]\n  purpose: [any]\n", "METADATA_ANY"),
                ("general-mixed", "metadata:\n  activity: [any]\n  purpose: [general, index]\n", "METADATA_GENERAL"),
                ("dim-missing", "metadata:\n  activity: [verify]\n", "METADATA_DIM"),
                ("extra-dim", "metadata:\n  activity: [verify]\n  purpose: [general]\n  color: [red]\n",
                 "METADATA_UNKNOWN"),
            ]
            for name, meta, _ in bad:
                write(root, f"packages/beta/skills/{name}/SKILL.md",
                      f"---\nname: {name}\ndescription: 用来测试 metadata 检查规则的样例 Skill。\n{meta}---\n正文\n")
            library = materials.load_library(root)
            for name, _, code in bad:
                with self.subTest(name=name):
                    found = [d.code for d in library.diagnostics if f"/{name}/" in d.path]
                    self.assertIn(code, found)
                    self.assertFalse(library.find("skill", "beta", name).valid)

    def test_skill_byte_size_warning(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            # 200 行中文：行数远低于 500 行上限，字节数却超过 16 KiB
            heavy = "".join("这一行是用来撑大体积的中文说明文字，三十个字左右一行。\n" for _ in range(200))
            write(root, "packages/alpha/skills/heavy/SKILL.md", fixture.skill("heavy", body=heavy))
            library = materials.load_library(root)
            found = [d for d in library.diagnostics if "/heavy/" in d.path]
            self.assertEqual([d.code for d in found], ["SKILL_TOO_LARGE"])
            self.assertEqual(found[0].level, "warning")
            self.assertTrue(library.find("skill", "alpha", "heavy").valid)
            small = [d for d in library.diagnostics if d.path.startswith("packages/alpha/skills/one/")]
            self.assertEqual(small, [])

    def test_package_and_preference_validation(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            write(root, "packages/gamma/skills/x/SKILL.md", fixture.skill("x"))
            write(root, "packages/delta/package-info.json", json.dumps({"name": "D", "description": "短", "extra": 1}))
            write(root, "packages/delta/preferences.json", json.dumps({
                "noDot": {"type": "boolean", "default": True, "description": "x"},
                "a.bad": {"type": "enum", "default": "z", "description": "x", "options": {"y": "Y", "w": "W"}},
                "a.one": {"type": "enum", "default": "y", "description": "x", "options": {"y": "Y"}},
                "a.kind": {"type": "number", "default": 1, "description": "x"},
                "a.ok": {"type": "boolean", "default": True, "description": "可以"},
            }))
            library = materials.load_library(root)
            found = codes(library)
            for expected in [("PACKAGE_INFO_MISSING", "error"), ("PACKAGE_INFO_FIELD", "error"),
                             ("DESCRIPTION_SHORT", "warning"), ("PREF_NAME", "error"),
                             ("PREF_ENUM_DEFAULT", "error"), ("PREF_ENUM", "error"), ("PREF_TYPE", "error")]:
                self.assertIn(expected, found)
            self.assertEqual(list(library.packages["delta"].preferences), ["a.ok"])

    def test_cross_path_and_broken_links(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            write(root, "packages/alpha/skills/linky/SKILL.md", fixture.skill(
                "linky", body="[ok](references/r.md) [up](../one/SKILL.md) [gone](nope.md) [web](https://x.y)\n"
                              "```\n[in code](missing.md)\n```\n"))
            write(root, "packages/alpha/skills/linky/references/r.md", "r\n")
            write(root, "packages/alpha/docs/cross.md",
                  fixture.doc().replace("# 文档", "[b](../../beta/package-info.json)"))
            library = materials.load_library(root)
            linky = [(d.code, d.level) for d in library.diagnostics if "linky" in d.path]
            self.assertIn(("CROSS_PATH", "warning"), linky)
            self.assertIn(("BROKEN_LINK", "error"), linky)
            self.assertEqual(len([c for c in linky if c[0] == "BROKEN_LINK"]), 1)
            cross = [d.code for d in library.diagnostics if d.path.endswith("cross.md")]
            self.assertEqual(cross, ["CROSS_PATH"])

    def test_dangling_references(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            card = ("---\nid: {id}\ntitle: t\ndate: \"2026-12-02\"\nkind: pattern\ntags: [x]\nsource: s\n---\n\n"
                    "## 要点\n\n{body}")
            write(root, "notes/lessons/L0001-a.md", card.format(
                id="L0001", body="- 见 L0002、L0009 与 Rule `nope-rule`、Rule `always-rule`、Skill `one`\n"
                                 "- 由原 L0007 并入\n```\nL0008\n```\n"))
            write(root, "notes/lessons/L0002-b.md", card.format(id="L0002", body="- 正文\n"))
            library = materials.load_library(root)
            dangling = [(d.path, d.line, d.message) for d in library.diagnostics if d.code == "DANGLING_REF"]
            self.assertEqual(len(dangling), 2)
            self.assertTrue(all(path == "notes/lessons/L0001-a.md" and line == 12 for path, line, _ in dangling))
            self.assertTrue(any("L0009" in m for _, _, m in dangling))
            self.assertTrue(any("nope-rule" in m for _, _, m in dangling))

    def test_rule_selection_checks(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            write(root, "packages/alpha/rules/orphan.md", fixture.rule("orphan-must", extra="verification: [x]\n"))
            write(root, "packages/alpha/rules/orphan-should.md", fixture.rule("orphan-should", "should"))
            write(root, "packages/alpha/rules/typo.md", fixture.rule(
                "typo-rule", extra="when:\n  operation: [code-change]\nverfication: [x]\n"))
            library = materials.load_library(root)
            got = {(d.path.split("/")[-1], d.code, d.level) for d in library.diagnostics if d.code.startswith("RULE_")}
            self.assertIn(("orphan.md", "RULE_NEVER_SELECTED", "error"), got)
            self.assertIn(("orphan-should.md", "RULE_NEVER_SELECTED", "warning"), got)
            self.assertIn(("typo.md", "RULE_WHEN_KEY_UNKNOWN", "error"), got)
            self.assertIn(("typo.md", "RULE_FIELD_UNKNOWN", "warning"), got)
            self.assertIn(("typo.md", "RULE_VERIFICATION_MISSING", "warning"), got)
            self.assertNotIn(("orphan.md", "RULE_VERIFICATION_MISSING", "warning"), got)
            # 有 when、always: true，或被别的规则 requires 的（base-rule），都能被选中，不报
            self.assertFalse({c for p, c, _ in got if p in ("http.md", "always.md", "base.md") and c == "RULE_NEVER_SELECTED"})

    def test_when_placeholder_values(self):
        # 2026-12 真实任务里 fix-at-root、minimal-necessary-change 写了 surfaces: [any]，修 bug 的画像永远选不中它们
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            write(root, "packages/alpha/rules/any.md", fixture.rule(
                "any-rule", "should", extra="when:\n  operations: [code-change]\n  surfaces: [any]\n"))
            write(root, "packages/alpha/rules/none.md", fixture.rule(
                "none-rule", "should", extra="when:\n  operations: [code-change]\n  effects: [none]\n"))
            library = materials.load_library(root)
            got = {(d.path.split("/")[-1], d.code, d.level) for d in library.diagnostics
                   if d.code == "RULE_WHEN_PLACEHOLDER"}
            self.assertEqual(got, {("any.md", "RULE_WHEN_PLACEHOLDER", "error"),
                                   ("none.md", "RULE_WHEN_PLACEHOLDER", "error")})

    def test_when_values_must_be_in_profile_vocabulary(self):
        # 规则 when 的取值只能用 spec/profile.json 里的正式值：别名、拼错都报错（否则永远选不中）
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            write(root, "packages/alpha/rules/alias.md", fixture.rule(
                "alias-rule", "should", extra="when:\n  operations: [bugfix]\n  surfaces: [client]\n"))
            write(root, "packages/alpha/rules/typo.md", fixture.rule(
                "typo-rule", "should", extra="when:\n  operations: [chang-prompt]\n"))
            library = materials.load_library(root)
            got = sorted((d.path.split("/")[-1], d.message.split("：")[0]) for d in library.diagnostics
                         if d.code == "RULE_WHEN_VALUE")
            self.assertEqual(got, [("alias.md", "when.operations 写了别名 bugfix"),
                                   ("alias.md", "when.surfaces 写了别名 client"),
                                   ("typo.md", "when.operations 的 chang-prompt 不在画像词表 spec/profile.json 里")])
            typo = next(d for d in library.diagnostics if d.code == "RULE_WHEN_VALUE" and "typo" in d.path)
            self.assertIn("change-prompt", typo.message)
            self.assertTrue(all(d.level == "error" for d in library.diagnostics if d.code == "RULE_WHEN_VALUE"))

    def test_lesson_body_checks(self):
        head = "---\nid: {id}\ntitle: t\ndate: \"2026-12-02\"\nkind: pattern\ntags: [x]\nsource: s\n---\n\n"
        good = "## 背景\n\n场景\n\n## 要点\n\n- 要点\n\n## 证据\n\n- 出处\n\n## 怎么用\n\n- 改之前先跑 X\n"
        with TempRepo(git_init=False) as root:
            write(root, "notes/lessons/L0001-good.md", head.format(id="L0001") + good)
            write(root, "notes/lessons/L0002-missing.md", head.format(id="L0002") + good.replace("## 证据\n\n- 出处\n\n", ""))
            write(root, "notes/lessons/L0003-order.md", head.format(id="L0003")
                  + "## 要点\n\n- a\n\n## 背景\n\nb\n\n## 证据\n\n- c\n\n## 怎么用\n\n- d\n")
            write(root, "notes/lessons/L0004-empty.md", head.format(id="L0004") + good.replace("- 要点", "- "))
            write(root, "notes/lessons/L0005-vague.md", head.format(id="L0005")
                  + good.replace("- 改之前先跑 X", "- 以后要注意这个问题"))
            library = materials.load_library(root)
            got = {(d.path.split("/")[-1][:5], d.code, d.level) for d in library.diagnostics}
            self.assertFalse({c for p, c, _ in got if p == "L0001"})
            self.assertIn(("L0002", "LESSON_SECTIONS", "error"), got)
            self.assertIn(("L0003", "LESSON_SECTIONS", "error"), got)
            self.assertIn(("L0004", "LESSON_SECTIONS", "error"), got)
            vague = [d for d in library.diagnostics if d.code == "LESSON_VAGUE_ADVICE"]
            self.assertEqual([(d.path.split("/")[-1][:5], d.level, d.line) for d in vague], [("L0005", "warning", 24)])

    def test_template_lesson_and_merged_card(self):
        from wskill import lessons
        with TempRepo(git_init=False) as root:
            folder = root / "notes" / "lessons"
            lessons.create(folder, "草稿", "pattern", ["x"], slug="draft")
            write(root, "notes/lessons/L0002-kept.md", "---\nid: L0002\ntitle: t\ndate: \"2026-12-02\"\nkind: pattern\n"
                  "tags: [x]\nsource: s\n---\n\n## 背景\n\na\n\n## 要点\n\n- b（由原 L0001 并入）\n\n"
                  "## 证据\n\n- c\n\n## 怎么用\n\n- d\n")
            library = materials.load_library(root)
            codes = [(d.path.split("/")[-1][:5], d.code) for d in library.diagnostics]
            self.assertIn(("L0001", "LESSON_PLACEHOLDER"), codes)
            self.assertIn(("L0001", "LESSON_SECTIONS"), codes)
            self.assertIn(("L0002", "MERGED_CARD_PRESENT"), codes)
            self.assertNotIn(("L0002", "DANGLING_REF"), codes)

    def test_merge_target_heavy(self):
        with TempRepo(git_init=False) as root:
            body = ("---\nid: L0009\ntitle: t\ndate: \"2026-12-02\"\nkind: pattern\ntags: [x]\nsource: s\n---\n\n"
                    "## 背景\n\na（由原 L0001、L0002 并入）\n\n## 要点\n\n- b（由原 L0003 并入）\n\n"
                    "## 证据\n\n- c\n\n## 怎么用\n\n- d\n")
            write(root, "notes/lessons/L0009-three.md", body)
            write(root, "notes/lessons/L0010-four.md", body.replace("L0009", "L0010").replace(
                "- c\n", "- c（由原 L0004 并入）\n"))
            library = materials.load_library(root)
            heavy = [(d.path.split("/")[-1][:5], d.level) for d in library.diagnostics if d.code == "MERGE_TARGET_HEAVY"]
            self.assertEqual(heavy, [("L0010", "warning")])

    def test_search_with_tags(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            write(root, "packages/beta/skills/verifier/SKILL.md", fixture.skill("verifier").replace(
                "activity: [implement]", "activity: [verify]"))
            library = materials.load_library(root)
            hits = materials.search(library.materials, [], {"activity": ["verify"]})
            self.assertEqual([m.key for m in hits], ["verifier"])
            self.assertEqual({m.key for m in materials.search(library.materials, ["http"])}, {"http-rule"})

    def test_cli_check_and_tags(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            code, payload = run_cli("check", "--root", str(root))
            self.assertEqual(code, 1)
            self.assertEqual(payload["errors"], 1)
            code, payload = run_cli("tags", "purpose", "--root", str(root))
            self.assertEqual(sorted(payload["values"]), ["general", "index"])
            code, payload = run_cli("tags", "purpose", "nope", "--root", str(root))
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
