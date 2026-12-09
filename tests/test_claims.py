"""证据声明模型：五个必须被拦住的判断，各有一组「该拦」与「不该拦」的用例。

1. 发现层（代码搜索平台、索引）与截图不能当事实层证据。
2. 单篇文章、或同团队的多篇文档，不能满足意图层的两个独立来源。
3. 同一次提交里的实现 + 它自己的单测，算同一处证据。
4. 外部参考（开源仓库）不能证明本人实现。
5. 他人成果不能进入「本人可直接用于简历」的集合。
"""

from __future__ import annotations

import unittest

from wskill import claims


def evidence(**overrides):
    item = {"source_layer": "fact", "ownership": "mine", "independence": "unknown",
            "locator": "src/service/history.py", "revision": "abc1234"}
    item.update(overrides)
    return item


def claim(layer="fact", resume=False, items=None, **overrides):
    data = {"id": "C1", "claim": "一句话结论", "layer": layer, "resume": resume,
            "evidence": items if items is not None else [evidence()]}
    data.update(overrides)
    return data


def codes(diags):
    return {d.code for d in diags}


class DiscoveryAndScreenshotTest(unittest.TestCase):
    def test_discovery_layer_is_not_proof(self):
        diags, verdict = claims.check_claim(claim(items=[
            evidence(),
            evidence(source_layer="discovery", locator="代码搜索平台：某项目也有这段实现", revision=""),
        ]), "t")
        self.assertIn("EVIDENCE_DISCOVERY_NOT_PROOF", codes(diags))
        self.assertFalse(verdict["ok"])

    def test_screenshot_is_not_evidence(self):
        diags, _ = claims.check_claim(claim(items=[
            evidence(),
            evidence(locator="docs/命中截图.png", independence="independent"),
        ]), "t")
        self.assertIn("EVIDENCE_SCREENSHOT", codes(diags))

    def test_missing_locator_is_not_evidence(self):
        diags, _ = claims.check_claim(claim(items=[evidence(locator="")]), "t")
        self.assertIn("EVIDENCE_LOCATOR_MISSING", codes(diags))


class IntentSourcesTest(unittest.TestCase):
    def test_single_article_is_not_two_sources(self):
        diags, _ = claims.check_claim(claim(layer="intent", items=[
            evidence(source_layer="intent", ownership="others", origin="某团队", locator="https://example.com/a"),
        ]), "t")
        self.assertIn("INTENT_SOURCES_INSUFFICIENT", codes(diags))

    def test_two_documents_from_one_team_are_one_source(self):
        diags, _ = claims.check_claim(claim(layer="intent", items=[
            evidence(source_layer="intent", ownership="others", origin="某团队", locator="https://example.com/a"),
            evidence(source_layer="intent", ownership="others", origin="某团队", locator="https://example.com/b",
                     independence="independent"),
        ]), "t")
        self.assertIn("INTENT_SOURCES_INSUFFICIENT", codes(diags))
        self.assertIn("EVIDENCE_INDEPENDENCE_MISMATCH", codes(diags))

    def test_two_independent_origins_are_enough(self):
        diags, verdict = claims.check_claim(claim(layer="intent", items=[
            evidence(source_layer="intent", ownership="others", origin="某团队", locator="https://example.com/a"),
            evidence(source_layer="intent", ownership="external_reference", origin="某开源项目",
                     locator="https://github.com/o/r/blob/sha/x.py", independence="independent"),
        ]), "t")
        self.assertEqual(codes(diags), set())
        self.assertTrue(verdict["ok"])


class SameCommitTest(unittest.TestCase):
    def test_implementation_with_its_own_unit_test_is_one_origin(self):
        diags, _ = claims.check_claim(claim(items=[
            evidence(locator="src/service/history.py", revision="abc1234"),
            evidence(locator="tests/test_history.py", revision="abc1234", independence="independent"),
        ]), "t")
        self.assertIn("EVIDENCE_INDEPENDENCE_MISMATCH", codes(diags))
        self.assertIn("FACT_CORROBORATION_MISSING", codes(diags))

    def test_second_implementation_in_same_commit_can_count(self):
        diags, verdict = claims.check_claim(claim(items=[
            evidence(locator="src/service/history.py", revision="abc1234"),
            evidence(locator="src/service/reader.py", revision="abc1234", independence="independent"),
        ]), "t")
        self.assertEqual(codes(diags), set())
        self.assertTrue(verdict["ok"])

    def test_other_commit_is_independent(self):
        diags, verdict = claims.check_claim(claim(items=[
            evidence(locator="src/service/history.py", revision="abc1234"),
            evidence(locator="tests/test_history.py", revision="def5678", independence="independent"),
        ]), "t")
        self.assertEqual(codes(diags), set())
        self.assertTrue(verdict["ok"])


class OwnershipTest(unittest.TestCase):
    def test_external_reference_cannot_be_the_implementation(self):
        diags, _ = claims.check_claim(claim(items=[
            evidence(ownership="external_reference", locator="https://github.com/o/r/blob/sha/x.py"),
            evidence(ownership="external_reference", locator="https://github.com/o/r/blob/sha/y.py",
                     independence="independent"),
        ]), "t")
        self.assertIn("FACT_IMPLEMENTATION_MISSING", codes(diags))

    def test_others_work_cannot_enter_resume_set(self):
        diags, verdict = claims.check_claim(claim(resume=True, items=[
            evidence(ownership="others", locator="src/other/history.py"),
            evidence(ownership="others", locator="src/other/reader.py", independence="independent"),
        ]), "t")
        self.assertIn("CLAIM_NOT_MINE", codes(diags))
        self.assertFalse(verdict["ok"])

    def test_missing_corroboration_blocks_resume_but_only_warns_otherwise(self):
        items = [evidence()]
        strict, _ = claims.check_claim(claim(resume=True, items=items), "t")
        loose, _ = claims.check_claim(claim(resume=False, items=items), "t")
        self.assertIn("FACT_CORROBORATION_MISSING", codes(strict))
        self.assertTrue(any(d.level == "error" for d in strict))
        self.assertTrue(all(d.level == "warning" for d in loose))

    def test_mine_with_independent_corroboration_passes(self):
        diags, verdict = claims.check_claim(claim(resume=True, items=[
            evidence(locator="src/service/history.py", revision="abc1234"),
            evidence(ownership="others", locator="src/other/reader.py", revision="def5678",
                     independence="independent"),
        ]), "t")
        self.assertEqual(codes(diags), set())
        self.assertTrue(verdict["ok"])
        self.assertEqual(verdict["mine"], 1)


class CounterexampleTest(unittest.TestCase):
    def test_counterexamples_are_recorded_but_do_not_support(self):
        diags, verdict = claims.check_claim(claim(layer="intent", items=[
            evidence(source_layer="intent", ownership="others", origin="某团队", locator="https://example.com/a"),
            evidence(source_layer="intent", ownership="external_reference", origin="某开源项目",
                     locator="https://github.com/o/r/blob/sha/x.py", independence="independent"),
            evidence(source_layer="intent", ownership="external_reference", origin="另一个开源项目",
                     locator="https://github.com/o/r2/blob/sha/y.py", stance="counterexample",
                     independence="independent"),
        ]), "t")
        self.assertEqual(codes(diags), set())
        self.assertEqual(verdict["counterexamples"], 1)
        self.assertEqual(verdict["independent"], 1)


class LedgerTest(unittest.TestCase):
    def test_repo_ledger_is_clean(self):
        import json
        from pathlib import Path

        from wskill.common import package_root

        path = package_root() / "notes" / "claims.json"
        if not path.is_file():
            self.skipTest("没有 notes/claims.json")
        diags, verdicts = claims.check_claims(json.loads(path.read_text(encoding="utf-8")), "notes/claims.json")
        self.assertEqual([d.render() for d in diags if d.level == "error"], [])
        self.assertTrue(verdicts)
        self.assertTrue(all(not v["resume"] or v["ok"] for v in verdicts))

    def test_malformed_ledger_is_reported(self):
        diags, verdicts = claims.check_claims({"claims": "x"}, "t")
        self.assertEqual([d.code for d in diags], ["CLAIMS_INVALID"])
        self.assertEqual(verdicts, [])


if __name__ == "__main__":
    unittest.main()
