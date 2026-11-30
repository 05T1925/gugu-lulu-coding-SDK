import json
import unittest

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
