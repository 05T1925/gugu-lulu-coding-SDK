"""运行结果契约：非法结果 fail closed，Node 产物由真实 Python CLI 进程读取。"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import run_cli
from wskill import runresult
from wskill.common import package_root

CASES = Path(__file__).resolve().parent / "run_result_cases"


def load_case(name: str) -> dict:
    return json.loads((CASES / f"{name}.json").read_text(encoding="utf-8"))


def codes(diags):
    return {item.code for item in diags}


class ValidationTest(unittest.TestCase):
    def test_valid_result(self):
        diags = runresult.validate_result(load_case("valid"))
        self.assertEqual([item.render() for item in diags], [])

    def test_invalid_results_fail_closed(self):
        expected = {
            "missing-fields": {"RUN_RESULT_FIELD_MISSING"},
            "unsupported-schema": {"RUN_RESULT_SCHEMA_UNSUPPORTED"},
            "command-success-mismatch": {"RUN_RESULT_STATUS_INCONSISTENT"},
            "failed-tests-verified": {"RUN_RESULT_VERIFICATION_INCONSISTENT"},
            "skipped-as-passed": {"RUN_RESULT_TEST_COUNTS"},
            "empty-evidence": {"RUN_RESULT_EVIDENCE_EMPTY"},
            "invalid-types": {"RUN_RESULT_FIELD_INVALID", "RUN_RESULT_UNKNOWN_FIELD"},
        }
        for name, wanted in expected.items():
            with self.subTest(case=name):
                diags = runresult.validate_result(load_case("valid" if name == "valid" else name))
                self.assertTrue(wanted.issubset(codes(diags)), [item.render() for item in diags])
                self.assertTrue(any(item.level == "error" for item in diags))

    def test_result_hash_is_stable_and_content_addressed(self):
        data = load_case("valid")
        first = runresult.result_hash(data)
        self.assertEqual(first, runresult.result_hash(data))
        self.assertTrue(first.startswith("sha256:"))
        data["runId"] = "local-run-other"
        self.assertNotEqual(first, runresult.result_hash(data))

    def test_markdown_distinguishes_verified_skipped_and_unknown(self):
        text = runresult.render_markdown(load_case("valid"))
        for heading in ("## 已实现", "## 已验证", "## 跳过", "## 未知与人工限制"):
            self.assertIn(heading, text)
        self.assertIn("passed 2", text)
        self.assertIn("skipped 1", text)
        self.assertIn("未验证外部服务", text)


class CliTest(unittest.TestCase):
    def test_valid_cli_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "summary.md"
            code, payload = run_cli("run-result", str(CASES / "valid.json"), "--markdown-out", str(output))
            self.assertEqual(code, 0)
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["summary"]["tests"]["passed"], 2)
            self.assertIn("## 已验证", output.read_text(encoding="utf-8"))

    def test_invalid_cli_does_not_write_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "summary.md"
            code, payload = run_cli("run-result", str(CASES / "empty-evidence.json"),
                                    "--markdown-out", str(output))
            self.assertEqual(code, 1)
            self.assertFalse(payload["ok"])
            self.assertFalse(output.exists())

    def test_require_verified_rejects_partial_result(self):
        data = load_case("valid")
        data["status"] = "partial"
        data["verification"] = {"status": "skipped", "evidence": []}
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "partial.json"
            source.write_text(json.dumps(data), encoding="utf-8")
            code, payload = run_cli("run-result", str(source), "--require", "verified")
            self.assertEqual(code, 1)
            self.assertTrue(any(item["code"] == "RUN_RESULT_NOT_VERIFIED"
                                for item in payload["diagnostics"]))


class CrossProcessTest(unittest.TestCase):
    def test_node_produces_result_and_python_cli_validates_it(self):
        if not shutil.which("node"):
            self.skipTest("没有 Node，无法运行真实跨进程用例")
        root = package_root()
        with tempfile.TemporaryDirectory() as folder:
            result_path = Path(folder) / "result.json"
            summary_path = Path(folder) / "summary.md"
            produced = subprocess.run(
                ["node", "examples/portable-agent-demo/run.mjs", "--output", str(result_path)],
                cwd=root, capture_output=True, text=True, check=False,
            )
            self.assertEqual(produced.returncode, 0, produced.stderr)
            checked = subprocess.run(
                [sys.executable, "-m", "wskill", "run-result", str(result_path),
                 "--markdown-out", str(summary_path), "--json"],
                cwd=root, capture_output=True, text=True, check=False,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr + checked.stdout)
            payload = json.loads(checked.stdout.strip().splitlines()[-1])
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["summary"]["tests"],
                             {"collected": 3, "passed": 2, "skipped": 1, "failed": 0})
            self.assertIn("## 跳过", summary_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
