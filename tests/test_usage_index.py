"""docs/usage-index.md 的引用要真实存在：改名、删卡、拆合并之后，这张索引不能悄悄指向不存在的东西。

只查表格行：右列反引号里的名字必须是本仓的 Rule 或 Skill，Lxxxx 必须是现存的卡片，每行最多 4 项；
「实测」列只能写 R17 / R18（对应 tests/selection_cases/ 里的真实任务样例）。全文出现的卡片号也要存在。
"""

from __future__ import annotations

import re
import unittest

from wskill import materials
from wskill.common import package_root

ROW_RE = re.compile(r"^\| (?P<scene>[^|]+?) \| (?P<read>[^|]+?) \| (?P<tested>[^|]*?) \|$")
NAME_RE = re.compile(r"`([a-z0-9][a-z0-9-]*)`")
CARD_RE = re.compile(r"\bL\d{4}\b")


class UsageIndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = package_root()
        cls.text = (root / "docs" / "usage-index.md").read_text(encoding="utf-8")
        library = materials.load_library(root)
        cls.names = {m.key for m in library.materials if m.kind in ("rule", "skill")}
        cls.cards = {path.name[:5] for path in (root / "notes" / "lessons").glob("L[0-9][0-9][0-9][0-9]-*.md")}
        cls.cases = {path.name[:7] for path in (root / "tests" / "selection_cases").glob("round*.json")}

    def rows(self):
        for line in self.text.splitlines():
            match = ROW_RE.match(line.strip())
            if match and match["scene"] not in ("场景", "---"):
                yield match

    def test_rows_reference_existing_materials_and_stay_short(self):
        rows = list(self.rows())
        self.assertGreaterEqual(len(rows), 8)
        for row in rows:
            with self.subTest(scene=row["scene"]):
                names = NAME_RE.findall(row["read"])
                cards = CARD_RE.findall(row["read"])
                self.assertEqual([n for n in names if n not in self.names], [], "不存在的 Rule / Skill")
                self.assertEqual([c for c in cards if c not in self.cards], [], "不存在的卡片")
                self.assertGreaterEqual(len(names) + len(cards), 1)
                self.assertLessEqual(len(names) + len(cards), 4, "每行最多 4 项，噪声是对使用者的惩罚")
                tested = row["tested"].split()
                self.assertTrue(set(tested) <= {"R17", "R18"}, tested)

    def test_every_card_mentioned_exists(self):
        self.assertEqual(sorted(set(CARD_RE.findall(self.text)) - self.cards), [])

    def test_tested_rows_have_a_real_task_case(self):
        mentioned = {tag for row in self.rows() for tag in row["tested"].split()}
        expected = {f"round{tag[1:]}" for tag in mentioned}
        self.assertEqual(sorted(expected - self.cases), [], "「实测」列引用的真实任务没有对应的选择回归样例")


if __name__ == "__main__":
    unittest.main()
