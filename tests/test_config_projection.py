import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests import fixture
from tests.helpers import TempRepo, git, run_cli, write
from wskill import config, materials, projection, rules


class HomeMixin:
    def setUp(self):
        self._home = tempfile.TemporaryDirectory()
        self._env = mock.patch.dict(os.environ, {"WSKILL_HOME": self._home.name})
        self._env.start()

    def tearDown(self):
        self._env.stop()
        self._home.cleanup()


def state(rows, kind, key, package="alpha"):
    row = next(r for r in rows if r["kind"] == kind and r["key"] == key and r["package"] == package)
    return row["include"], row["visibility"]


class SelectionTest(HomeMixin, unittest.TestCase):
    def test_layer_merge(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root, {"harness": {"packages": {
                "alpha": {"include": True, "skills": {"two": {"visibility": "visible"}}},
                "beta": {"skills": {"one": {"include": True}}}}}})
            library = materials.load_library(root)
            rows, _ = config.effective(library)
            self.assertEqual(state(rows, "skill", "one"), (True, "visible"))
            self.assertEqual(state(rows, "skill", "two"), (True, "visible"))
            self.assertEqual(state(rows, "rule", "base-rule"), (True, "searchable"))
            self.assertEqual(state(rows, "agents-md", "AGENTS"), (True, "visible"))
            # 重名由 check 报 error，但选择照常生效；投影时按包 ID 取第一份（投影不断供）
            beta = next(r for r in rows if r["package"] == "beta")
            self.assertTrue(beta["include"])
            self.assertNotIn("skipped", beta)

            personal = {"harness": {"packages": {"alpha": {"include": False, "skills": {"one": {"include": True}},
                                                           "agentsMd": {"include": True}}}}}
            rows, _ = config.effective(library, personal)
            self.assertEqual(state(rows, "skill", "one"), (True, "visible"))
            self.assertEqual(state(rows, "skill", "two"), (False, "visible"))
            self.assertEqual(state(rows, "rule", "always-rule")[0], False)
            self.assertEqual(state(rows, "agents-md", "AGENTS")[0], True)

    def test_invalid_selection_and_unknown_package(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root, {"harness": {"packages": {"ghost": {"include": True},
                                                          "alpha": {"skills": {"one": {"visibility": "loud"}}}}}})
            _, diags = config.effective(materials.load_library(root))
            self.assertEqual(sorted(d.code for d in diags), ["SELECTION_INVALID", "UNKNOWN_PACKAGE"])


class PreferenceTest(HomeMixin, unittest.TestCase):
    def test_list_get_set(self):
        with TempRepo(git_init=False) as root:
            library = materials.load_library(fixture.build(root))
            items = {i["name"]: i for i in config.pref_list(library)}
            self.assertEqual(items["alpha/git.autoPush"]["source"], "default")
            self.assertIs(config.pref_set(library, "alpha/git.autoPush", "true"), True)
            self.assertIs(config.pref_get(library, "alpha/git.autoPush"), True)
            with self.assertRaises(config.ConfigError) as ctx:
                config.pref_set(library, "alpha/mode.style", "c")
            self.assertEqual(ctx.exception.code, "PREF_VALUE")
            with self.assertRaises(config.ConfigError) as ctx:
                config.pref_get(library, "alpha/nope.x")
            self.assertEqual(ctx.exception.code, "PREF_UNDECLARED")
            personal = config.read_personal()
            personal["preferences"]["alpha"]["mode.style"] = "zzz"
            config.write_personal(personal)
            self.assertEqual({i["name"]: i["source"] for i in config.pref_list(library)}["alpha/mode.style"], "invalid")
            with self.assertRaises(config.ConfigError):
                config.pref_get(library, "alpha/mode.style")
            self.assertEqual(oct(config.personal_path().stat().st_mode)[-3:], "600")


class ProjectionTest(HomeMixin, unittest.TestCase):
    def test_apply_creates_updates_and_cleans(self):
        with TempRepo() as root:
            fixture.build(root)
            code, result = run_cli("apply", "--root", str(root))
            self.assertEqual(code, 0, result)
            created = set(result["projection"]["created"])
            self.assertIn(".agents/skills/one", created)
            self.assertNotIn(".agents/skills/two", created)
            self.assertTrue({"AGENTS.gen.md", "RULES.gen.md", "DOCS.gen.md", ".claude/skills"} <= created)
            skill_md = (root / ".agents/skills/one/SKILL.md").read_text()
            self.assertIn(projection.MARK, skill_md)
            self.assertTrue((root / ".agents/skills/one/references").is_symlink())
            rules_md = (root / "RULES.gen.md").read_text()
            self.assertIn("always-rule", rules_md)
            self.assertNotIn("base-rule", rules_md)
            self.assertIn("一条约定", (root / "AGENTS.gen.md").read_text())

            code, again = run_cli("apply", "--if-changed", "--root", str(root))
            self.assertEqual(again["state"], "synced")
            self.assertNotIn("projection", again)
            write(root, "packages/alpha/skills/one/SKILL.md", fixture.skill("one", body="新正文\n"))
            code, check = run_cli("apply", "--check", "--root", str(root))
            self.assertEqual(check["state"], "pending")
            code, result = run_cli("apply", "--root", str(root))
            self.assertEqual(result["projection"]["updated"], [".agents/skills/one"])

            run_cli("config", "set", "--root", str(root),
                    stdin=json.dumps({"harness": {"packages": {"alpha": {"include": False}}}}))
            self.assertFalse((root / ".agents/skills/one").exists())
            self.assertFalse((root / "RULES.gen.md").exists())

    def test_never_overwrites_user_content(self):
        with TempRepo() as root:
            fixture.build(root)
            write(root, ".agents/skills/one/SKILL.md", "---\nname: one\n---\n我自己的\n")
            write(root, "RULES.gen.md", "手写的\n")
            git(root, "add", "RULES.gen.md")
            git(root, "commit", "-q", "-m", "tracked")
            code, result = run_cli("apply", "--root", str(root))
            skipped = {d["path"] for d in result["diagnostics"] if d["code"] == "PROJECTION_SKIPPED"}
            self.assertEqual(skipped, {".agents/skills/one", "RULES.gen.md"})
            self.assertEqual((root / ".agents/skills/one/SKILL.md").read_text(), "---\nname: one\n---\n我自己的\n")
            self.assertEqual((root / "RULES.gen.md").read_text(), "手写的\n")

    def test_duplicate_skill_first_package_wins(self):
        with TempRepo() as root:
            fixture.build(root)
            write(root, "packages/beta/skills/one/SKILL.md", fixture.skill("one", body="beta 版\n"))
            write(root, "wskill.config.json", json.dumps({"harness": {"packages": {
                "alpha": {"include": True}, "beta": {"include": True}}}}))
            rows, _ = config.effective(materials.load_library(root))
            _, diags = projection.project(root, root, rows)
            self.assertIn("SKILL_NAME_DUP", [d.code for d in diags])
            self.assertIn("正文", (root / ".agents/skills/one/SKILL.md").read_text())

    def test_zero_injection_and_scenes(self):
        with TempRepo() as root:
            fixture.build(root)
            run_cli("apply", "--root", str(root))
            code, preview = run_cli("scene", "apply", "zero", "--root", str(root))
            self.assertEqual((code, preview["error"]["code"]), (1, "SCENE_CONFIRM_REQUIRED"))
            code, result = run_cli("scene", "apply", "zero", "--yes", "--root", str(root))
            self.assertEqual(code, 0, result)
            self.assertIn("disable-model-invocation: true", (root / ".agents/skills/one/SKILL.md").read_text())
            self.assertIn("allow_implicit_invocation: false",
                          (root / ".agents/skills/one/agents/openai.yaml").read_text())
            self.assertFalse((root / "AGENTS.gen.md").exists())
            code, listing = run_cli("scene", "list", "--root", str(root))
            self.assertEqual(listing["current"], "zero")

            run_cli("scene", "apply", "all", "--yes", "--root", str(root))
            self.assertEqual(run_cli("scene", "list", "--root", str(root))[1]["current"], "all")
            code, saved = run_cli("scene", "save", "mine", "--name", "我的", "--root", str(root))
            self.assertEqual(code, 0)
            self.assertEqual(run_cli("scene", "list", "--root", str(root))[1]["current"], "all")
            run_cli("scene", "apply", "default", "--yes", "--root", str(root))
            self.assertEqual(run_cli("scene", "list", "--root", str(root))[1]["current"], "default")
            self.assertTrue((root / "AGENTS.gen.md").exists())
            code, error = run_cli("scene", "save", "zero", "--root", str(root))
            self.assertEqual(error["error"]["code"], "SCENE_RESERVED")

    def test_projection_to_external_target(self):
        with TempRepo() as root, tempfile.TemporaryDirectory() as other:
            fixture.build(root)
            code, result = run_cli("apply", "--target", other, "--root", str(root))
            self.assertEqual(code, 0)
            rules_md = (Path(other) / "RULES.gen.md").read_text()
            expected = os.path.relpath((root / "packages/alpha/rules/always.md").resolve(), Path(other).resolve())
            self.assertIn(expected, rules_md)
            self.assertTrue((Path(other) / ".agents/skills/one/SKILL.md").is_file())


class RuleSelectionTest(unittest.TestCase):
    def test_select_required_unresolved_and_requires(self):
        with TempRepo(git_init=False) as root:
            library = materials.load_library(fixture.build(root))
            pool = [m for m in library.materials if m.kind == "rule"]
            result = rules.select(pool, {"operations": ["call-external", "code-change"]})
            self.assertEqual(sorted(r["id"] for r in result["required"]), ["always-rule", "base-rule", "http-rule"])
            self.assertEqual([u["id"] for u in result["unresolved"]], ["java-rule"])
            self.assertEqual(result["missingDimensions"], ["languages"])
            self.assertEqual(result["verification"], ["always-ok", "timeout"])

            result = rules.select(pool, {"operations": ["code-change"], "languages": "java"})
            self.assertEqual(sorted(r["id"] for r in result["required"]), ["always-rule", "java-rule"])
            self.assertEqual(result["unresolved"], [])

    def test_cli(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            code, payload = run_cli("rules", "--profile", "-", "--root", str(root),
                                    stdin=json.dumps({"operations": ["call-external"], "languages": ["go"]}))
            self.assertEqual(code, 0)
            self.assertEqual(sorted(r["id"] for r in payload["required"]), ["always-rule", "base-rule", "http-rule"])
            self.assertEqual(payload["outsideSelection"], [])
            self.assertEqual(payload["unknownProfileValues"], {})

    def test_cli_normalizes_aliases_and_rejects_unknown_values(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            # 别名换成正式值后照常命中
            code, payload = run_cli("rules", "--profile", "-", "--root", str(root),
                                    stdin=json.dumps({"operations": ["call-external"], "languages": ["golang"],
                                                      "effects": ["none"]}))
            self.assertEqual(code, 0)
            self.assertEqual(payload["profile"]["languages"], ["go"])
            self.assertEqual(payload["profile"]["effects"], [])
            self.assertEqual([m["given"] for m in payload["mapped"]], ["golang", "none"])
            # 词表里没有的取值：报错退出，并给出近似的正式值
            code, payload = run_cli("rules", "--profile", "-", "--root", str(root),
                                    stdin=json.dumps({"operations": ["call-externl"]}))
            self.assertEqual(code, 1)
            self.assertEqual(payload["unknownProfileValues"], {"operations": ["call-externl"]})
            self.assertIn("call-external", payload["diagnostics"][0]["message"])

    def test_cli_reports_matches_outside_selected_packages(self):
        with TempRepo(git_init=False) as root:
            fixture.build(root)
            write(root, "packages/beta/rules/beta-http.md", fixture.rule(
                "beta-http", extra="when:\n  operations: [call-external]\nverification: [x]\n"))
            profile = json.dumps({"operations": ["call-external"], "languages": ["go"]})
            code, payload = run_cli("rules", "--profile", "-", "--root", str(root), stdin=profile)
            self.assertNotIn("beta-http", [r["id"] for r in payload["required"]])
            self.assertEqual([r["id"] for r in payload["outsideSelection"]], ["beta-http"])
            code, payload = run_cli("rules", "--profile", "-", "--ignore-include", "--root", str(root), stdin=profile)
            self.assertIn("beta-http", [r["id"] for r in payload["required"]])
            self.assertEqual(payload["outsideSelection"], [])


if __name__ == "__main__":
    unittest.main()
