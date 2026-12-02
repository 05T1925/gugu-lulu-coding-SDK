import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import TempRepo, git, run_cli, write
from wskill import init, install
from wskill.common import package_root


class InitTest(unittest.TestCase):
    def test_detect_node_and_python(self):
        with TempRepo(git_init=False) as root:
            write(root, "package.json", json.dumps({"scripts": {"test": "jest", "lint": "eslint ."}}))
            write(root, "yarn.lock", "")
            write(root, "pyproject.toml", "[tool.pytest.ini_options]\n")
            stacks, checks = init.detect(root)
            self.assertEqual(stacks, ["node", "python"])
            commands = [c["command"] for c in checks]
            self.assertIn("yarn test", commands)
            self.assertIn("yarn lint", commands)
            self.assertIn("python3 -m pytest -q", commands)

    def test_plan_then_apply_never_overwrites(self):
        with TempRepo() as root:
            git(root, "config", "--unset", "core.hooksPath")
            write(root, "AGENTS.md", "mine\n")
            write(root, ".gitignore", "node_modules/")
            code, payload = run_cli("init", str(root))
            actions = {a["path"]: a["action"] for a in payload["actions"]}
            self.assertEqual(actions["AGENTS.md"], "skip")
            self.assertEqual(actions[".wskill/gate.json"], "create")
            self.assertFalse((root / ".wskill").exists())

            code, payload = run_cli("init", str(root), "--apply", "--claude")
            self.assertEqual(code, 0)
            self.assertEqual((root / "AGENTS.md").read_text(), "mine\n")
            self.assertEqual((root / "CLAUDE.md").read_text(), "@AGENTS.md\n")
            gate = json.loads((root / ".wskill/gate.json").read_text())
            self.assertTrue(any("wskill scan" in c["command"] for c in gate["checks"]))
            ignore = (root / ".gitignore").read_text()
            self.assertTrue(ignore.startswith("node_modules/\n"))
            self.assertIn("AGENTS.local.md", ignore)
            hook = root / ".githooks" / "pre-commit"
            self.assertTrue(os.access(hook, os.X_OK))
            self.assertTrue(os.access(root / ".githooks" / "pre-push", os.X_OK))
            self.assertIn("wskill scan --push", (root / ".githooks" / "pre-push").read_text())
            self.assertEqual(git(root, "config", "core.hooksPath").strip(), ".githooks")

            code, payload = run_cli("init", str(root), "--apply")
            self.assertTrue(all(a["action"] == "skip" for a in payload["actions"]))

    def test_generated_gate_runs_in_repo_without_commits(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            _, checks = init.detect(root)
            whitespace = next(c for c in checks if c["name"] == "空白检查")
            completed = subprocess.run(whitespace["command"], shell=True, cwd=root, capture_output=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_respects_existing_hooks_path(self):
        with TempRepo() as root:
            git(root, "config", "core.hooksPath", ".husky")
            plan, _ = init.build_plan(root, hooks=True, claude=False)
            self.assertFalse(any(a["path"].startswith(".githooks") for a in plan.actions))
            self.assertTrue(any(".husky" in f for f in plan.findings))

    def test_agents_template_renders_project_name(self):
        with TempRepo(git_init=False) as root:
            _, contents = init.build_plan(root, hooks=False, claude=False)
            self.assertIn(f"# {root.name} · Agent 指令", contents["AGENTS.md"])
            self.assertNotIn("{{", contents["AGENTS.md"])


class InstallTest(unittest.TestCase):
    def test_link_conflict_and_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = Path(tmp) / "claude-skills"
            fake_root = Path(tmp) / "repo"
            for name in ("alpha", "beta", "gamma"):
                write(fake_root, f".agents/skills/{name}/SKILL.md", f"---\nname: {name}\n---\nbody\n")
            with mock.patch.dict(os.environ, {"WSKILL_HOST_CLAUDE": str(host)}), \
                    mock.patch.object(install, "package_root", return_value=fake_root):
                skills = [p.name for p in install.projected(fake_root)]
                self.assertEqual(skills, ["alpha", "beta", "gamma"])
                (host / skills[0]).mkdir(parents=True)

                actions = install.plan(["claude"])
                by_skill = {a["skill"]: a["action"] for a in actions}
                self.assertEqual(by_skill[skills[0]], "conflict")
                self.assertTrue(all(by_skill[name] == "link" for name in skills[1:]))

                install.apply(actions)
                self.assertTrue((host / skills[-1]).is_symlink())
                self.assertTrue((host / skills[0]).is_dir() and not (host / skills[0]).is_symlink())
                again = {a["skill"]: a["action"] for a in install.plan(["claude"])}
                self.assertEqual(again[skills[-1]], "ok")

                # 取消选择后（投影里没了），--apply 会清掉指向本仓的旧软链
                import shutil
                shutil.rmtree(fake_root / ".agents/skills/gamma")
                stale = {a["skill"]: a["action"] for a in install.plan(["claude"])}
                self.assertEqual(stale["gamma"], "unlink")
                install.apply(install.plan(["claude"]))
                self.assertFalse((host / "gamma").is_symlink())

                install.apply(install.plan(["claude"], uninstall=True))
                self.assertFalse((host / "beta").exists())
                self.assertTrue((host / skills[0]).is_dir() and not (host / skills[0]).is_symlink())

    def test_conflict_reports_whether_copy_matches(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = Path(tmp) / "agents-skills"
            fake_root = Path(tmp) / "repo"
            for name in ("same", "stale"):
                write(fake_root, f".agents/skills/{name}/SKILL.md", f"---\nname: {name}\n---\nv2\n")
                write(fake_root, f".agents/skills/{name}/references/a.md", "ref\n")
            # 同名副本：一份与本仓逐文件相同，一份少了 references 且正文是旧版
            write(host, "same/SKILL.md", "---\nname: same\n---\nv2\n")
            write(host, "same/references/a.md", "ref\n")
            write(host, "stale/SKILL.md", "---\nname: stale\n---\nv1\n")
            with mock.patch.dict(os.environ, {"WSKILL_HOST_AGENTS": str(host)}), \
                    mock.patch.object(install, "package_root", return_value=fake_root):
                actions = {a["skill"]: a for a in install.plan(["agents"])}
            self.assertEqual(actions["same"]["action"], "conflict")
            self.assertIs(actions["same"]["same_content"], True)
            self.assertIs(actions["stale"]["same_content"], False)
            self.assertIn("不同", actions["stale"]["note"])
            # 只报告，不动副本
            self.assertEqual((host / "stale/SKILL.md").read_text(), "---\nname: stale\n---\nv1\n")

    def test_tree_digest_ignores_dotfiles_and_sees_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            write(a, "SKILL.md", "x\n")
            write(b, "SKILL.md", "x\n")
            write(b, ".DS_Store", "junk")
            self.assertEqual(install.tree_digest(a), install.tree_digest(b))
            write(b, "extra.md", "")
            self.assertNotEqual(install.tree_digest(a), install.tree_digest(b))


if __name__ == "__main__":
    unittest.main()
