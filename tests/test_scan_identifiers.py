"""敏感词匹配的标识符边界：第二十一轮误伤实录的回归。

误伤：类名 ProfileCliTest / SignalVocabCheckTest 被清单里的标识符片段命中（它们是某个长标识符的尾部片段）。
规则：ASCII 标识符样式的敏感词，前面紧贴标识符字符、或后面紧贴小写字母/数字/下划线时，不算命中；
独立出现、在字符串或注释里、作为驼峰前缀（后面是大写新词）仍然算。
"""

from __future__ import annotations

import unittest

from wskill import scan
from wskill.common import package_root


class IdentifierBoundaryTest(unittest.TestCase):
    def test_identifier_fragment_is_not_a_denylist_hit(self):
        # 用合成词 qTest 复现同样的形状，避免把真实敏感词写进仓库
        deny = ["qTest"]
        self.assertEqual(scan.scan_line("class ProfileClqTest(unittest.TestCase):", deny), [])
        self.assertEqual(scan.scan_line("class SignalVocabCheckqTest:", deny), [])
        self.assertEqual(scan.scan_line("val myqTest = 1", deny), [], "长标识符的尾部片段")
        self.assertEqual(scan.scan_line("val qtester = 1", deny), [], "长单词的开头片段")

    def test_real_occurrences_still_hit(self):
        deny = ["qTest"]
        self.assertTrue(scan.scan_line("const qTest = 1;", deny))
        self.assertTrue(scan.scan_line("// 走 qTest 平台", deny))
        self.assertTrue(scan.scan_line("class qTestClient {", deny), "作为驼峰前缀仍是这个名字")
        self.assertTrue(scan.scan_line("class ProfileClqTest {} // qTest", deny), "同行后面真出现")

    def test_non_identifier_words_unchanged(self):
        self.assertTrue(scan.scan_line("本文提到西瓜", ["西瓜"]))  # 非标识符词保持子串匹配
        self.assertTrue(scan.scan_line("some plain words", ["plain"]))

    def test_real_denylist_no_longer_hits_class_names(self):
        root = package_root()
        if not (root / ".wskill" / "denylist.local.txt").is_file():
            self.skipTest("本机清单不存在")
        deny = scan.load_denylist(root)
        self.assertEqual(scan.scan_line("class ProfileCliTest(unittest.TestCase):", deny), [])
        self.assertEqual(scan.scan_line("class SignalVocabCheckTest(unittest.TestCase):", deny), [])
        candidates = [w for w in deny if len(w) == 5 and w.lower().endswith("test")]
        if candidates:
            # 动态拼接，不把清单词写进仓库
            self.assertTrue(scan.scan_line("// platform: " + candidates[0], deny))


if __name__ == "__main__":
    unittest.main()
