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
