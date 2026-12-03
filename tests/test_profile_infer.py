"""wskill profile --diff：从 diff 反推画像。

三层测试：
1. 信号表每条信号的正例 / 反例（55 条信号逐条跑，含路径与内容两类）。
2. 仓内的合成 diff（与两次真实改动同形状、标识符通用化）：反推 → 合并画像 → 选择，硬断言。
3. 真实 diff：业务代码不进公开仓，文件只在本机；设了 WSKILL_PROFILE_REAL_DIFFS 才跑，
   断言与合成夹具相同（落选规则被选中、无关规则不新增、建议级误报为 0）。
"""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

from tests.helpers import TempRepo, git, run_cli, write
from wskill import infer, materials, rules
from wskill.common import package_root
from wskill.signals import SignalTable

ROOT = package_root()
CASES = ROOT / "tests" / "profile_cases"
SELECTION = ROOT / "tests" / "selection_cases"


def _library():
    return materials.load_library(ROOT)


def _select(library, profile):
    normalized, _, unknown = library.vocab.normalize(profile)
    assert not unknown, unknown
    everything = [m for m in library.materials if m.kind == "rule" and m.valid]
    return {r["id"] for r in rules.select(everything, normalized)["required"]}


def _base_profile(name):
    data = json.loads((SELECTION / name).read_text(encoding="utf-8"))
    return data["cases"][0]["profile"]


class SignalExamplesTest(unittest.TestCase):
    """每条信号：正例必须命中，反例必须不命中。"""

    @classmethod
    def setUpClass(cls):
        cls.table = _library().signals

    def test_table_is_valid(self):
        library = _library()
        self.assertEqual([d.render() for d in library.diagnostics if d.code.startswith("SIGNAL_")], [])
        self.assertGreaterEqual(len(self.table.signals), 40)

    def test_path_examples(self):
        for signal in self.table.signals:
            if signal.kind != "path":
                continue
            with self.subTest(signal=signal.id):
                self.assertTrue(signal.matches_path(signal.raw["hit"]), "正例没命中")
                self.assertFalse(signal.matches_path(signal.raw["miss"]), "反例误命中")

    def _file_for(self, signal, lines):
        glob = (signal.files or ["**/*.java"])[0]
        path = glob.replace("**/", "").replace("**", "dir").replace("*", "sample")
        if signal.skip_tests and self.table.is_test_file(path):
            path = "src/main/" + path
        diff_lines = []
        new_no = 1
        for raw in lines:
            marker, body = raw[0], raw[1:]
            if marker == "+":
                diff_lines.append(infer.DiffLine("add", body, new_no)); new_no += 1
            elif marker == "-":
                diff_lines.append(infer.DiffLine("del", body, None))
            else:
                diff_lines.append(infer.DiffLine("ctx", body, new_no)); new_no += 1
        return infer.ChangedFile(path, "M", [infer.Hunk("@@", diff_lines)])

    def test_content_examples(self):
        for signal in self.table.signals:
            if signal.kind != "content":
                continue
            with self.subTest(signal=signal.id):
                hit = self._file_for(signal, signal.raw["hit"])
                miss = self._file_for(signal, signal.raw["miss"])
                self.assertTrue(any(f.signal == signal.id for f in infer._content_findings(self.table, [hit])),
                                "正例没命中")
                self.assertFalse(any(f.signal == signal.id for f in infer._content_findings(self.table, [miss])),
                                 "反例误命中")


class InferRulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = _library().signals

    def analyze(self, text):
        return infer.analyze(self.table, infer.parse_diff(text))

    def test_dao_change_without_ddl_is_not_schema_migration(self):
        text = ("diff --git a/src/main/java/app/dao/UserDao.java b/src/main/java/app/dao/UserDao.java\n"
                "--- a/src/main/java/app/dao/UserDao.java\n+++ b/src/main/java/app/dao/UserDao.java\n"
                "@@ -1,3 +1,4 @@\n+    @Select(\"select * from users where id = ?\")\n     User find(long id);\n")
        result = self.analyze(text)
        self.assertNotIn("schema-migration", result["certain"])
        self.assertNotIn("schema-migration", result["suggestions"])
        self.assertIn("query-data", result["certain"])       # @Select 是确定的查询改动
        self.assertIn("query-data", result["suggestions"])   # DAO 路径只作建议

    def test_logging_near_persist_sink_is_not_storage_format(self):
        text = ("diff --git a/src/main/java/app/HistoryUpdater.java b/src/main/java/app/HistoryUpdater.java\n"
                "--- a/src/main/java/app/HistoryUpdater.java\n+++ b/src/main/java/app/HistoryUpdater.java\n"
                "@@ -1,6 +1,7 @@\n+            LOG.info(\"refresh start\");\n"
                "             ObjectNode entry = MAPPER.createObjectNode();\n"
                "             entry.put(\"resp\", payload);\n"
                "             record.setHistory(MAPPER.writeValueAsString(root));\n"
                "             sessionDao.update(record);\n")
        result = self.analyze(text)
        self.assertNotIn("change-storage-format", result["certain"])
        self.assertNotIn("change-storage-format", result["suggestions"])

    def test_assignment_not_feeding_the_persisted_object_is_only_a_suggestion(self):
        text = ("diff --git a/src/main/java/app/HistoryUpdater.java b/src/main/java/app/HistoryUpdater.java\n"
                "--- a/src/main/java/app/HistoryUpdater.java\n+++ b/src/main/java/app/HistoryUpdater.java\n"
                "@@ -1,5 +1,6 @@\n+            String payload = clean(answer);\n"
                "             record.setHistory(MAPPER.writeValueAsString(root));\n"
                "             sessionDao.update(record);\n")
        result = self.analyze(text)
        self.assertNotIn("change-storage-format", result["certain"])
        self.assertIn("change-storage-format", result["suggestions"])

    def test_signal_table_itself_is_not_a_model_or_eval_change(self):
        # dogfood 发现：信号表里的正则样例（judge_model、temperature）会被当成模型/评测改动
        text = ("diff --git a/spec/profile-signals.json b/spec/profile-signals.json\n"
                "--- a/spec/profile-signals.json\n+++ b/spec/profile-signals.json\n"
                "@@ -1,2 +1,3 @@\n+    \"match\": \"judge_model|temperature\",\n")
        result = self.analyze(text)
        self.assertEqual(result["certain"], [])
        self.assertEqual(result["suggestions"], {})

    def test_snake_case_retry_budget_suggests_compensate(self):
        # 第三个独立场景（评测仓一次真实的 429 重试窗口修复）发现：retry-word 原来只认驼峰命名
        text = ("diff --git a/tools/lab/provider_throttle.py b/tools/lab/provider_throttle.py\n"
                "--- a/tools/lab/provider_throttle.py\n+++ b/tools/lab/provider_throttle.py\n"
                "@@ -1,3 +1,4 @@\n+        allowed = record['count'] < policy['max_retries']\n"
                "         deadline = row.get('retry_deadline_ms')\n")
        result = self.analyze(text)
        self.assertIn("compensate", result["suggestions"])
        self.assertNotIn("compensate", result["certain"])

    def test_deleted_file_only_does_not_crash(self):
        text = ("diff --git a/src/main/java/app/Old.java b/src/main/java/app/Old.java\n"
                "deleted file mode 100644\n--- a/src/main/java/app/Old.java\n+++ /dev/null\n"
                "@@ -1,2 +0,0 @@\n-class Old {}\n")
        result = self.analyze(text)
        self.assertEqual(result["files"][0]["status"], "D")
        self.assertIn("java", result["languages"])


class DiffRegressionTest(unittest.TestCase):
    """反推 → 画像 → 选择：当时落选的规则要被选中，判为无关的规则不能新增。"""

    @classmethod
    def setUpClass(cls):
        cls.library = _library()

    def check_round17(self, text):
        base = _base_profile("round17-capi-history.json")
        result = infer.analyze(self.library.signals, infer.parse_diff(text))
        before = _select(self.library, base)
        self.assertNotIn("schema-migration", before, "基线画像本来就选中它，回归就没意义了")
        merged = infer.merge(base, result["certain"], result["languages"])
        after = _select(self.library, merged)
        self.assertIn("change-storage-format", merged["operations"])
        self.assertIn("schema-migration", after, "反推后必须选中当时落选的 schema-migration")
        self.assertEqual(sorted(after - before), ["schema-migration"], "不能多选出别的规则")
        self.assertEqual(result["suggestions"], {}, "这次真实改动不该有拿不准的建议")
        return result, merged

    def check_round18(self, text):
        base = _base_profile("round18-rn-holiday-skin.json")
        result = infer.analyze(self.library.signals, infer.parse_diff(text))
        before = _select(self.library, base)
        merged = infer.merge(base, result["certain"], result["languages"])
        after = _select(self.library, merged)
        self.assertEqual(after, before, "这次改动没有专项动作，反推不该多选出任何规则")
        self.assertEqual(result["suggestions"], {}, "前端改动不该误推任何动作")
        self.assertEqual(result["certain"], ["code-change"])
        return result, merged

    def test_synthetic_diffs(self):
        r17, _ = self.check_round17((CASES / "round17-history-cache.diff").read_text(encoding="utf-8"))
        self.assertIn("java", r17["languages"])
        self.check_round18((CASES / "round18-campaign-skin.diff").read_text(encoding="utf-8"))

    def test_real_diffs_when_available_locally(self):
        folder = os.environ.get("WSKILL_PROFILE_REAL_DIFFS")
        if not folder or not Path(folder).is_dir():
            self.skipTest("真实 diff 含业务代码，只在本机：设 WSKILL_PROFILE_REAL_DIFFS 后跑")
        result, merged = self.check_round17((Path(folder) / "round17.diff").read_text(encoding="utf-8"))
        evidence = [f for f in result["findings"] if "change-storage-format" in f.operations]
        self.assertEqual(len(evidence), 2, "新旧两条写入路径都要有证据")
        self.check_round18((Path(folder) / "round18.diff").read_text(encoding="utf-8"))


class ProfileCommandTest(unittest.TestCase):
    def test_diff_infers_and_never_writes_the_profile_file(self):
        with TempRepo() as root:
            write(root, "src/main/java/app/dao/UserDao.java", "class UserDao {\n    User find(long id) { return null; }\n}\n")
            git(root, "add", "."); git(root, "commit", "-qm", "init")
            write(root, "src/main/java/app/dao/UserDao.java",
                  "class UserDao {\n    @Select(\"select * from users\")\n    User find(long id) { return null; }\n}\n")
            base = root / "task.json"
            base.write_text(json.dumps({"operations": ["code-change", "fix-bug"], "languages": ["java"],
                                        "surfaces": ["server"], "platforms": ["server"]}), encoding="utf-8")
            before = base.read_text(encoding="utf-8")
            code, payload = run_cli("profile", "--diff", "--profile", str(base), "--root", str(root))
            self.assertEqual(code, 0)
            self.assertEqual(base.read_text(encoding="utf-8"), before, "不许改用户的画像文件")
            self.assertIn("query-data", payload["profile"]["operations"])
            self.assertNotIn("schema-migration", payload["profile"]["operations"])
            self.assertTrue(payload["findings"], "每个推断都要带证据")
            for finding in payload["findings"]:
                self.assertTrue(finding["path"] and finding["signal"])

    def test_storage_format_patch_and_selection(self):
        with TempRepo() as root:
            body = ("class HistoryUpdater {\n"
                    "    void refresh() {\n"
                    "        ObjectNode entry = MAPPER.createObjectNode();\n"
                    "        record.setHistory(MAPPER.writeValueAsString(root));\n"
                    "        sessionDao.update(record);\n"
                    "    }\n}\n")
            write(root, "src/main/java/app/HistoryUpdater.java", body)
            git(root, "add", "."); git(root, "commit", "-qm", "init")
            changed = body.replace("        ObjectNode entry = MAPPER.createObjectNode();",
                                   "        String ragResp = clean(answer);\n"
                                   "        ObjectNode entry = MAPPER.createObjectNode();\n"
                                   "        entry.put(\"rag_resp\", ragResp);")
            write(root, "src/main/java/app/HistoryUpdater.java", changed)
            code, payload = run_cli("profile", "--diff", "--root", str(root))
            self.assertEqual(code, 0)
            self.assertIn("change-storage-format", payload["profile"]["operations"])
            self.assertEqual(payload["patch"], {})
            self.assertTrue(any(f["signal"] == "persisted-sink-strict" for f in payload["findings"]))

    def test_without_diff_lists_near_misses_with_vocab_explanation(self):
        profile = json.dumps(_base_profile("round17-capi-history.json"))
        code, payload = run_cli("profile", "--profile", "-", "--root", str(ROOT), stdin=profile)
        self.assertEqual(code, 0)
        self.assertIn("change-agent-action", payload["nearMisses"])
        self.assertIn("patch", payload)

    def test_unknown_profile_value_is_an_error(self):
        code, payload = run_cli("profile", "--profile", "-", "--root", str(ROOT), stdin=json.dumps({"operations": ["fix-buug"]}))
        self.assertEqual(code, 1)
        self.assertEqual(payload["diagnostics"][0]["code"], "PROFILE_VALUE_UNKNOWN")


class SignalVocabGuardTest(unittest.TestCase):
    def test_signal_operation_outside_vocabulary_is_an_error(self):
        with TempRepo(git_init=False) as root:
            write(root, "spec/profile-signals.json", json.dumps({"signals": [
                {"id": "bad", "kind": "path", "confidence": "certain", "operations": ["chang-storage"],
                 "why": "x", "globs": ["**/dao/**"], "hit": "a/dao/x.java", "miss": "a/b.java"}]}))
            library = materials.load_library(root)
            self.assertTrue(any(d.code == "SIGNAL_OPERATION_UNKNOWN" for d in library.diagnostics))


if __name__ == "__main__":
    unittest.main()
