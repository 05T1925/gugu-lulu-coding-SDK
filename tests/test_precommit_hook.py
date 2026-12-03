"""pre-commit 钩子的退出码路径，以及轻量门禁的边界。

钩子用仓库内的 bin/wskill；测试用替身脚本模拟 scan / gate 的失败，验证命中即拦、
输出里有 路径行号提示与 --no-verify 的有意识绕过说明。轻量门禁不写门禁证据。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.helpers import TempRepo, run_cli, write
from wskill.common import package_root

STUB = """#!/bin/sh
case "$1" in
  scan) exit ${STUB_SCAN:-0} ;;
  gate) exit ${STUB_GATE:-0} ;;
  check) exit ${STUB_CHECK:-0} ;;
esac
exit 0
"""


class PreCommitHookTest(unittest.TestCase):
    def make_repo(self, root: Path):
        write(root, "bin/wskill", STUB)
        (root / "bin" / "wskill").chmod(0o755)
        hook_dir = root / ".githooks"
        hook_dir.mkdir(exist_ok=True)
        shutil.copy(package_root() / ".githooks" / "pre-commit", hook_dir / "pre-commit")

    def run_hook(self, root: Path, **env):
        return subprocess.run(["sh", ".githooks/pre-commit"], cwd=root, capture_output=True, text=True,
                              env={**os.environ, **env})

    def test_clean_commit_passes(self):
        with TempRepo() as root:
            self.make_repo(root)
            result = self.run_hook(root)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_scan_hit_blocks_and_mentions_bypass(self):
        with TempRepo() as root:
            self.make_repo(root)
            result = self.run_hook(root, STUB_SCAN="1")
            self.assertEqual(result.returncode, 1)
            self.assertIn("路径:行号", result.stderr)
            self.assertIn("--no-verify", result.stderr)

    def test_quick_gate_failure_blocks(self):
        with TempRepo() as root:
            self.make_repo(root)
            result = self.run_hook(root, STUB_GATE="1")
            self.assertEqual(result.returncode, 1)
            self.assertIn("轻量门禁", result.stderr)
            self.assertIn("--no-verify", result.stderr)


class QuickGateTest(unittest.TestCase):
    def test_quick_skips_unit_tests_and_writes_no_evidence(self):
        with TempRepo() as root:
            write(root, ".wskill/gate.json", json.dumps({"version": 1, "checks": [
                {"name": "slow unit", "kind": "unit", "command": "exit 1"},
                {"name": "fast static", "kind": "static", "command": "true"},
            ]}))
            code, payload = run_cli("gate", "--quick", "--base", "HEAD", "--root", str(root))
            self.assertEqual(code, 0, payload)
            by_name = {r["name"]: r for r in payload["results"]}
            self.assertEqual(by_name["fast static"]["status"], "passed")
            self.assertNotIn("slow unit", by_name, "--quick 不该跑单测")
            self.assertFalse((root / ".wskill" / "last-gate.local.json").exists(),
                             "轻量门禁不写证据，免得冒充完整验证")

    def test_full_gate_still_runs_unit_tests(self):
        with TempRepo() as root:
            write(root, ".wskill/gate.json", json.dumps({"version": 1, "checks": [
                {"name": "slow unit", "kind": "unit", "command": "exit 1"},
                {"name": "fast static", "kind": "static", "command": "true"},
            ]}))
            code, payload = run_cli("gate", "--all", "--root", str(root))
            self.assertEqual(code, 1)
            self.assertTrue((root / ".wskill" / "last-gate.local.json").exists())


if __name__ == "__main__":
    unittest.main()
