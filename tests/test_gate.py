import json
import os
import unittest
from pathlib import Path

from tests.helpers import TempRepo, git, run_cli, write
from wskill import gate


def gate_config(root, checks, unchecked=None):
    write(root, ".wskill/gate.json", json.dumps({"version": 1, "checks": checks, "unchecked": unchecked or []}))


class GlobTest(unittest.TestCase):
    def test_glob_semantics(self):
        cases = [
            ("src/**", "src/a/b.py", True), ("src/**", "lib/a.py", False),
            ("*.py", "a/b/c.py", True), ("src/*.py", "src/a/b.py", False),
            ("**/test_*.py", "test_x.py", True), ("docs/", "docs/a/b.md", True),
        ]
        for pattern, path, expected in cases:
            with self.subTest(pattern=pattern, path=path):
                self.assertEqual(bool(gate.glob_to_regex(pattern).match(path)), expected)

    def test_exclude_wins_but_still_counts_as_judged(self):
        self.assertEqual(gate.match_paths("src/gen/a.py", ["src/**", "!src/gen/**"]), (False, True))


class SelectTest(unittest.TestCase):
    def setUp(self):
        self.checks = [gate.Check("py", "x", paths=["*.py"]), gate.Check("always", "y"),
                       gate.Check("needs", "z", needs_base=True)]

    def test_path_selection(self):
        decisions, unjudged = gate.select(self.checks, [{"paths": ["*.md"], "why": "doc"}],
                                          ["README.md"], False, "main")
        self.assertEqual(unjudged, [])
        self.assertTrue(decisions["py"].startswith("跳过"))
        self.assertEqual(decisions["always"], "")
        self.assertEqual(decisions["needs"], "")

    def test_unjudged_file_forces_full_run(self):
        decisions, unjudged = gate.select(self.checks, [], ["Makefile"], False, "main")
        self.assertEqual(unjudged, ["Makefile"])
        self.assertEqual(decisions["py"], "")

    def test_no_base_runs_all_but_skips_needs_base(self):
        decisions, _ = gate.select(self.checks, [], None, False, None)
        self.assertEqual(decisions["py"], "")
        self.assertIn("base", decisions["needs"])


class RunTest(unittest.TestCase):
    def test_end_to_end(self):
        with TempRepo() as root:
            gate_config(root, [
                {"name": "ok", "kind": "unit", "command": "true", "paths": ["*.py"]},
                {"name": "bad", "kind": "static", "command": "echo boom && exit 3", "paths": ["*.py"]},
                {"name": "after", "command": "true", "skip_if_failed": True},
                {"name": "docs-only", "command": "true", "paths": ["docs/**"]},
            ], [{"paths": [".wskill/**"], "why": "配置"}])
            git(root, "add", ".")
            git(root, "commit", "-q", "-m", "config")
            git(root, "checkout", "-q", "-b", "feature")
            write(root, "a.py", "x = 1\n")
            code, report = run_cli("gate", "--base", "main", "--root", str(root))
            self.assertEqual(code, 1)
            status = {item["name"]: item for item in report["results"]}
            self.assertEqual(status["ok"]["status"], "passed")
            self.assertEqual(status["bad"]["status"], "failed")
            self.assertEqual(status["bad"]["exit_code"], 3)
            self.assertIn("boom", status["bad"]["tail"])
            self.assertEqual(status["after"]["status"], "skipped")
            self.assertEqual(status["docs-only"]["status"], "skipped")
            self.assertTrue(report["scope"].startswith("按路径选"))

    def test_dry_run_and_base_placeholder(self):
        with TempRepo() as root:
            gate_config(root, [{"name": "scan", "command": "echo {base}", "needs_base": True}])
            code, report = run_cli("gate", "--base", "main", "--dry-run", "--root", str(root))
            self.assertEqual(code, 0)
            self.assertEqual(report["verdict"], "planned")
            self.assertEqual(report["results"][0]["command"], "echo main")

    def test_missing_ref_and_bad_config(self):
        with TempRepo() as root:
            gate_config(root, [{"name": "x", "command": "true", "kind": "weird"}, {"command": "y"}],
                        [{"paths": ["a"]}])
            code, report = run_cli("gate", "--base", "nope", "--root", str(root))
            self.assertEqual(code, 1)
            self.assertIn("ref 不存在", report["scope"])
            codes = sorted(d["code"] for d in report["diagnostics"])
            self.assertEqual(codes, ["CHECK_INVALID", "CHECK_KIND_INVALID", "UNCHECKED_WHY_MISSING"])

    def test_missing_config(self):
        with TempRepo() as root:
            code, report = run_cli("gate", "--root", str(root))
            self.assertEqual(code, 1)
            self.assertEqual(report["diagnostics"][0]["code"], "GATE_CONFIG_MISSING")


if __name__ == "__main__":
    unittest.main()


class FreshnessTest(unittest.TestCase):
    def test_record_tracks_the_verified_snapshot(self):
        with TempRepo() as root:
            gate_config(root, [{"name": "ok", "command": "true"}])
            write(root, "a.py", "x = 1\n")
            git(root, "add", "."); git(root, "commit", "-qm", "init")
            self.assertEqual(gate.freshness(root)["state"], "none")
            code, payload = run_cli("gate", "--root", str(root))
            self.assertEqual((code, payload["recorded"]["verdict"]), (0, "passed"))
            self.assertEqual(gate.freshness(root)["state"], "fresh")
            write(root, "a.py", "x = 2\n")                       # 验证之后又改了代码
            self.assertEqual(gate.freshness(root)["state"], "stale")
            git(root, "commit", "-qam", "change")                 # 提交了也一样：验证的不是这一版
            self.assertEqual(gate.freshness(root)["state"], "stale")
            code, payload = run_cli("gate", "--fresh", "--root", str(root))
            self.assertEqual((code, payload["state"]), (1, "stale"))
            run_cli("gate", "--root", str(root))
            code, payload = run_cli("gate", "--fresh", "--root", str(root))
            self.assertEqual((code, payload["state"]), (0, "fresh"))
            git(root, "add", "-A"); git(root, "commit", "-qm", "same content")  # 原样提交验证过的内容，证据仍有效
            self.assertEqual(gate.freshness(root)["state"], "fresh")
            write(root, "new.py", "y = 1\n")                     # 新增未跟踪文件也算改动
            self.assertEqual(gate.freshness(root)["state"], "stale")

    def test_failed_and_partial_runs(self):
        with TempRepo() as root:
            gate_config(root, [{"name": "bad", "command": "exit 3"}, {"name": "ok", "command": "true"}])
            git(root, "add", "."); git(root, "commit", "-qm", "init")
            run_cli("gate", "--root", str(root))
            self.assertEqual(gate.freshness(root)["state"], "failed")
            code, payload = run_cli("gate", "--only", "ok", "--root", str(root))
            self.assertIsNone(payload.get("recorded"))           # 只跑部分检查不算完整验证
            self.assertEqual(gate.freshness(root)["state"], "failed")

    def test_close_refuses_stale_evidence(self):
        from wskill import delivery
        with TempRepo() as root:
            gate_config(root, [{"name": "ok", "command": "true"}])
            write(root, "a.py", "x = 1\n")
            git(root, "add", "."); git(root, "commit", "-qm", "init")
            run_cli("gate", "--root", str(root))
            name = delivery.create(root, "fresh-close", {"title": "t", "kind": "bugfix"})["name"]
            delivery.update(root, name, {"summary": "修好了"})
            self.assertEqual(gate.freshness(root)["state"], "fresh")   # 交付笔记不算代码改动
            write(root, "a.py", "x = 2\n")
            with self.assertRaises(delivery.DeliveryError) as ctx:
                delivery.close(root, name)
            self.assertIn("stale", str(ctx.exception))
            run_cli("gate", "--root", str(root))
            self.assertEqual(delivery.close(root, name)["status"], "closed")

    def test_snapshot_with_gitignore(self):
        with TempRepo() as root:
            gate_config(root, [{"name": "ok", "command": "true"}])
            write(root, ".gitignore", ".wskill/*.local.json\ndeliveries/\n")
            write(root, "a.py", "x = 1\n")
            git(root, "add", "."); git(root, "commit", "-qm", "init")
            run_cli("gate", "--root", str(root))
            snapshot = gate.worktree_snapshot(root)
            self.assertTrue(snapshot["fingerprint"], snapshot)
            git(root, "add", "-A")                                 # 只是暂存，内容没变
            self.assertEqual(gate.freshness(root)["state"], "fresh")


class RecordsLocationTest(unittest.TestCase):
    """别人的仓库里用 wskill：交付、决策、门禁记录默认写到仓库外，不进对方的 Git 树。"""

    def setUp(self):
        import tempfile
        from unittest import mock
        self._home = tempfile.TemporaryDirectory()
        self._env = mock.patch.dict(os.environ, {"WSKILL_HOME": self._home.name})
        self._env.start()
        os.environ.pop("WSKILL_RECORDS_DIR", None)

    def tearDown(self):
        self._env.stop()
        self._home.cleanup()

    def test_foreign_repo_writes_outside_and_gate_still_works(self):
        from wskill import records
        with TempRepo() as root:
            write(root, "a.py", "x = 1\n")
            git(root, "add", "."); git(root, "commit", "-qm", "init")
            where = records.locate(root)
            self.assertEqual(where.mode, "outside")
            self.assertTrue(str(where.records_root).startswith(self._home.name))
            # 门禁配置也放仓库外
            outside_config = where.records_root / "gate.json"
            outside_config.parent.mkdir(parents=True, exist_ok=True)
            outside_config.write_text(json.dumps({"version": 1, "checks": [{"name": "ok", "command": "true"}]}),
                                      encoding="utf-8")
            code, payload = run_cli("gate", "--root", str(root))
            self.assertEqual((code, payload["recorded"]["verdict"]), (0, "passed"))
            code, payload = run_cli("delivery", "create", "fix-x", "--title", "t", "--kind", "bugfix", "--root", str(root))
            self.assertEqual(code, 0)
            name = payload["manifest"]["name"]
            run_cli("decide", name, "--root", str(root),
                    stdin=json.dumps({"type": "design", "subject": "s", "action": "accept", "reason": "r"}))
            self.assertEqual(git(root, "status", "--porcelain"), "")      # 对方仓库里什么都没多
            self.assertTrue((where.records_root / "deliveries" / name / "decisions.jsonl").is_file())
            code, payload = run_cli("gate", "--fresh", "--root", str(root))
            self.assertEqual((code, payload["state"]), (0, "fresh"))
            run_cli("delivery", "update", name, "--root", str(root), stdin=json.dumps({"summary": "修好了"}))
            write(root, "a.py", "x = 2\n")                                   # 收口按代码所在仓库查证据
            code, payload = run_cli("delivery", "close", name, "--root", str(root))
            self.assertEqual((code, payload["error"]["code"]), (1, "INCOMPLETE"))

    def test_worktrees_share_deliveries_but_not_gate_records(self):
        from wskill import records
        with TempRepo() as root:
            other = Path(str(root) + "-wt")
            git(root, "worktree", "add", "-q", "-b", "topic", str(other))
            try:
                a, b = records.locate(root), records.locate(other)
                self.assertEqual(a.records_root, b.records_root)
                self.assertNotEqual(a.gate_record, b.gate_record)
            finally:
                git(root, "worktree", "remove", "--force", str(other))

    def test_in_repo_when_managed_ignored_or_explicit(self):
        from wskill import records
        with TempRepo() as root:
            write(root, ".git/info/exclude", "deliveries/\n.wskill/\n")       # 用的人自己在本地忽略了
            self.assertEqual(records.locate(root).mode, "ignored")
            self.assertEqual(records.locate(root).records_root, root)
        with TempRepo() as root:
            gate_config(root, [{"name": "ok", "command": "true"}])
            self.assertEqual(records.locate(root).mode, "managed")
        with TempRepo() as root, TempRepo(git_init=False) as elsewhere:
            where = records.locate(root, str(elsewhere))
            self.assertEqual((where.mode, where.records_root), ("explicit", elsewhere))
            os.environ["WSKILL_RECORDS_DIR"] = str(elsewhere)
            self.assertEqual(records.locate(root).mode, "env")
