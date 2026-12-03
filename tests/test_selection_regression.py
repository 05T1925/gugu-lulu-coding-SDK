"""规则选择的回归线：用真实任务的画像跑本仓库的全部规则（不看包选择），
断言该选中的都选中、复盘判定无关的都不选中。改 wskill/rules.py、spec/profile.json 或任何 Rule 的 when 时会跑到。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from wskill import materials, rules
from wskill.common import package_root

CASES = Path(__file__).resolve().parent / "selection_cases"


class SelectionRegressionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        library = materials.load_library(package_root())
        cls.vocab = library.vocab
        cls.rules = [m for m in library.materials if m.kind == "rule" and m.valid]
        cls.when_errors = [d.render() for d in library.diagnostics
                           if d.code in ("RULE_WHEN_VALUE", "RULE_WHEN_PLACEHOLDER", "RULE_WHEN_KEY_UNKNOWN")]

    def select(self, profile):
        normalized, _, unknown = self.vocab.normalize(profile)
        self.assertEqual(unknown, {}, f"画像里有词表外的取值：{unknown}")
        return {r["id"] for r in rules.select(self.rules, normalized)["required"]}

    def test_library_when_values_are_all_in_vocabulary(self):
        self.assertEqual(self.when_errors, [])

    def test_real_task_profiles(self):
        files = sorted(CASES.glob("*.json"))
        self.assertTrue(files)
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            by_name = {}
            for case in data["cases"]:
                with self.subTest(file=path.name, case=case["name"]):
                    got = self.select(case["profile"])
                    by_name[case["name"]] = got
                    if case.get("sameAs"):
                        self.assertEqual(got, by_name[case["sameAs"]], "别名写的画像要和正式值选出同样的规则")
                    missing = sorted(set(case.get("mustSelect", {})) - got)
                    self.assertEqual(missing, [], f"该选中却没选中：{missing}")
                    extra = sorted(set(case.get("mustNotSelect", {})) & got)
                    self.assertEqual(extra, [], f"复盘判定无关却被选中：{extra}")
                    if case.get("nearMissesExclude"):
                        normalized, _, _ = self.vocab.normalize(case["profile"])
                        near = {rule for ids in rules.near_misses(self.rules, normalized, got).values() for rule in ids}
                        noisy = sorted(set(case["nearMissesExclude"]) & near)
                        self.assertEqual(noisy, [], f"「只差 operations」里不该出现：{noisy}")
                    known = {r.key for r in self.rules}
                    stale = sorted((set(case.get("mustSelect", {})) | set(case.get("mustNotSelect", {}))) - known)
                    self.assertEqual(stale, [], f"样例里引用的规则已不存在：{stale}")


if __name__ == "__main__":
    unittest.main()
