"""wskill scan-compare：新旧敏感词规则集对拍（第 22 轮手工做法的固化）。

- 消除的命中只列不判，逐条人工确认是误伤还是漏判；
- 新增的命中必须为空，否则退出码非 0；
- 漏判场景必须能被列出来（新规则集丢了词时，真实命中会出现在「消除」清单里）。
"""

from __future__ import annotations

import unittest

from tests.helpers import TempRepo, run_cli, write

CODE = "class ProfileClqTest(unittest.TestCase):\n    pass\n\nconst qTest = 1;\n"


class ScanCompareTest(unittest.TestCase):
    def test_eliminates_only_the_identifier_fragment(self):
        with TempRepo() as root:
            write(root, "a.py", CODE)
            write(root, "old.txt", "qTest\n")
            write(root, "new.txt", "qTest\n")
            code, payload = run_cli("scan-compare", "--old", str(root / "old.txt"), "--new", str(root / "new.txt"),
                                    "--legacy-old", "--paths", "a.py", "--root", str(root))
            self.assertEqual(code, 0)
            self.assertEqual(payload["introduced"], [])
            self.assertEqual([r["line"] for r in payload["eliminated"]], [1], "只有类名片段被消除")
            self.assertNotIn("qTest", str(payload["eliminated"]), "不打印命中原文")

    def test_a_new_miss_shows_up_in_eliminated(self):
        """故意让新规则漏判：新清单里删掉这个词，真实命中必须出现在消除清单里。"""
        with TempRepo() as root:
            write(root, "a.py", CODE)
            write(root, "old.txt", "qTest\n")
            write(root, "new.txt", "# 空的新规则集\n")
            code, payload = run_cli("scan-compare", "--old", str(root / "old.txt"), "--new", str(root / "new.txt"),
                                    "--paths", "a.py", "--root", str(root))
            self.assertEqual(code, 0)
            self.assertEqual([r["line"] for r in payload["eliminated"]], [4],
                             "第 4 行是真实命中，被列出来等人工判为漏判（类名那行在新规则下本来就不算，不出现）")

    def test_introduced_hits_fail(self):
        with TempRepo() as root:
            write(root, "a.py", CODE)
            write(root, "old.txt", "qTest\n")
            write(root, "new.txt", "qTest\nclass\n")
            code, payload = run_cli("scan-compare", "--old", str(root / "old.txt"), "--new", str(root / "new.txt"),
                                    "--paths", "a.py", "--root", str(root))
            self.assertEqual(code, 1)
            self.assertTrue(payload["introduced"])
            self.assertFalse(payload["ok"])


if __name__ == "__main__":
    unittest.main()
