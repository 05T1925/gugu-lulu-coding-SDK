"""project-context v1：只读探测、任务契约、人工覆盖与真实离线闭环。"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import write
from wskill import projectcontext
from wskill.common import package_root


def codes(diags):
    return {item.code for item in diags}


class ProjectContextTest(unittest.TestCase):
    def test_python_example_separates_detected_declared_inferred_and_unknown(self):
        root = package_root() / "examples" / "project-context-python"
        data, diags = projectcontext.build_project_context(root)
        self.assertEqual([d.render() for d in diags], [])
        self.assertIn("AGENTS.md", data["detected"]["instructionFiles"])
        self.assertIn("pyproject.toml", data["detected"]["dependencyFiles"])
        self.assertEqual(data["declared"]["taskContract"]["goal"], "验证虚构花坛面积计算")
        self.assertIn("python", data["inferred"]["languages"])
        self.assertNotIn("testCommands", data["unknown"])
        self.assertEqual(data["taskContract"]["acceptanceCommands"],
                         ["python3 -m unittest discover -s tests -v"])

    def test_node_example_infers_package_manager_without_turning_it_into_declaration(self):
        root = package_root() / "examples" / "project-context-node"
        data, diags = projectcontext.build_project_context(root)
        self.assertEqual([d.render() for d in diags], [])
        self.assertEqual(data["inferred"]["packageManagers"], ["npm"])
        self.assertEqual(data["inferred"]["testCommands"], ["npm test"])
        self.assertEqual(data["declared"]["testScripts"]["test"],
                         "node --test --test-reporter=tap test/*.test.mjs")
        self.assertNotIn("testScripts", data["inferred"])

    def test_missing_test_configuration_and_contract_stay_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write(root, "pyproject.toml", "[project]\nname='x'\n")
            data, diags = projectcontext.build_project_context(root)
            self.assertEqual([d.render() for d in diags], [])
            self.assertIn("testCommands", data["unknown"])
            self.assertIn("taskContract.goal", data["unknown"])
            self.assertEqual(data["taskContract"]["acceptanceCommands"], [])

    def test_conflicting_instruction_families_do_not_invent_priority(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write(root, "AGENTS.md", "base\n")
            write(root, "CLAUDE.md", "host specific\n")
            data, diags = projectcontext.build_project_context(root)
            self.assertEqual([d.render() for d in diags], [])
            self.assertIn("instructionPrecedence", data["unknown"])

    def test_manual_override_is_applied_with_trace_not_as_project_declaration(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write(root, ".agent/task-contract.json", json.dumps({"schemaVersion": 1, "goal": "原目标"}))
            write(root, ".agent/overrides.json", json.dumps({
                "schemaVersion": 1,
                "overrides": [{"path": "taskContract.goal", "value": "人工目标",
                               "reason": "评审确认", "source": "review-001"}],
            }))
            data, diags = projectcontext.build_project_context(root)
            self.assertEqual([d.render() for d in diags], [])
            self.assertEqual(data["declared"]["taskContract"]["goal"], "原目标")
            self.assertEqual(data["taskContract"]["goal"], "人工目标")
            self.assertEqual(data["overrides"][0]["source"], "review-001")
            self.assertNotIn("taskContract.goal", data["unknown"])

    def test_invalid_contract_and_override_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write(root, ".agent/task-contract.json", json.dumps({"schemaVersion": 2, "scope": "src"}))
            _, diags = projectcontext.build_project_context(root)
            self.assertIn("TASK_CONTRACT_SCHEMA_UNSUPPORTED", codes(diags))
            self.assertIn("TASK_CONTRACT_FIELD_INVALID", codes(diags))

    def test_contract_path_cannot_escape_project_root(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            root.mkdir()
            outside = Path(folder) / "outside.json"
            outside.write_text('{"schemaVersion": 1}', encoding="utf-8")
            _, diags = projectcontext.build_project_context(root, contract_path=outside)
            self.assertIn("PROJECT_CONTEXT_PATH_ESCAPE", codes(diags))

    def test_scan_does_not_execute_project_scripts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write(root, "package.json", json.dumps({
                "scripts": {"test": "touch should-not-exist"},
                "dependencies": {},
            }))
            data, diags = projectcontext.build_project_context(root)
            self.assertEqual([d.render() for d in diags], [])
            self.assertFalse((root / "should-not-exist").exists())
            self.assertEqual(data["declared"]["testScripts"]["test"], "touch should-not-exist")


class OfflineFlowTest(unittest.TestCase):
    def test_python_and_node_context_to_run_result_to_summary(self):
        if not shutil.which("node"):
            self.skipTest("没有 Node，无法运行跨语言闭环")
        repo = package_root()
        for name in ("project-context-python", "project-context-node"):
            with self.subTest(project=name), tempfile.TemporaryDirectory() as folder:
                root = repo / "examples" / name
                context_path = Path(folder) / "project-context.json"
                result_path = Path(folder) / "run-result.json"
                summary_path = Path(folder) / "delivery.md"
                context = subprocess.run(
                    [sys.executable, "-m", "wskill", "project-context", str(root),
                     "--output", str(context_path), "--json"],
                    cwd=repo, capture_output=True, text=True, check=False,
                )
                self.assertEqual(context.returncode, 0, context.stderr + context.stdout)
                produced = subprocess.run(
                    ["node", "examples/portable-agent-demo/run-task.mjs",
                     "--context", str(context_path), "--output", str(result_path)],
                    cwd=repo, capture_output=True, text=True, check=False,
                )
                self.assertEqual(produced.returncode, 0, produced.stderr + produced.stdout)
                checked = subprocess.run(
                    [sys.executable, "-m", "wskill", "run-result", str(result_path),
                     "--require", "verified", "--markdown-out", str(summary_path), "--json"],
                    cwd=repo, capture_output=True, text=True, check=False,
                )
                self.assertEqual(checked.returncode, 0, checked.stderr + checked.stdout)
                payload = json.loads(checked.stdout.strip().splitlines()[-1])
                self.assertEqual(payload["summary"]["tests"],
                                 {"collected": 3, "passed": 2, "skipped": 1, "failed": 0})
                self.assertIn("## 未知与人工限制", summary_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
