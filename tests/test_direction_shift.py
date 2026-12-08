"""台账的转方向判定：连续 3 轮「新增 0 且未做存量审计」强制下一轮转方向。"""

from __future__ import annotations

import unittest

from tests.helpers import write

from wskill import lessons


def row(n, added, removed=()):
    return {"round": n, "added": added, "removed": list(removed)}


class DirectionShiftTest(unittest.TestCase):
    def test_three_zero_rounds_trigger(self):
        ledger = [row(19, 0), row(20, 0), row(21, 0), row(22, 0)]
        verdict = lessons.direction_shift(ledger)
        self.assertTrue(verdict["trigger"])
        self.assertEqual([r["round"] for r in verdict["rounds"]], [20, 21, 22])

    def test_a_round_with_new_cards_breaks_the_streak(self):
        self.assertFalse(lessons.direction_shift([row(20, 0), row(21, 1), row(22, 0)])["trigger"])

    def test_a_round_of_merges_is_not_zero_growth(self):
        self.assertFalse(lessons.direction_shift([row(20, 0), row(21, 0), row(22, 0, ["L0001"])])["trigger"])

    def test_missing_added_counts_as_unknown_not_zero(self):
        self.assertFalse(lessons.direction_shift([row(20, 0), row(21, 0), {"round": 22, "removed": []}])["trigger"])

    def test_engineering_output_breaks_the_streak(self):
        # 有工程 / 真实任务产出的轮次不是停滞（第 24 轮：解耦建 MR + 接 pre-commit，新增卡 0）
        ledger = [row(21, 0), row(22, 0), {**row(23, 0), "kind": "engineering"}]
        self.assertFalse(lessons.direction_shift(ledger)["trigger"])
        ledger.append(row(24, 0))
        self.assertFalse(lessons.direction_shift(ledger)["trigger"])

    def test_engineering_kind_needs_evidence(self):
        from tests.helpers import TempRepo, run_cli
        with TempRepo() as root:
            write(root, "notes/lessons/L0001-a.md", "---\nid: L0001\n---\n")
            code, payload = run_cli("lesson", "churn", "--record", "--round-kind", "engineering", "--root", str(root))
            self.assertIsNone(payload["recorded"].get("kind"), "没凭据不能自称 engineering")
            self.assertEqual([d["code"] for d in payload["diagnostics"]], ["LEDGER_KIND_UNPROVEN"])
            code, payload = run_cli("lesson", "churn", "--record", "--round-kind", "engineering",
                                    "--round-evidence", "MR !481", "--root", str(root))
            self.assertEqual(payload["recorded"]["kind"], "engineering")

    def test_not_enough_rounds(self):
        self.assertFalse(lessons.direction_shift([row(21, 0), row(22, 0)])["trigger"])


if __name__ == "__main__":
    unittest.main()
