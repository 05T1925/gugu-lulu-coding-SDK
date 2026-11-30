import unittest

from wskill import frontmatter
from wskill.frontmatter import FrontmatterError


class ParseTest(unittest.TestCase):
    def test_scalars_lists_and_nested(self):
        meta, body = frontmatter.parse(
            "---\n"
            "name: demo-skill\n"
            "description: 做一件事；在某种情况下使用\n"
            "flag: true\n"
            "count: 3\n"
            "empty: null\n"
            "quoted: \"a: b # not comment\"\n"
            "single: 'it''s'\n"
            "tags: [a, \"b c\", 1]\n"
            "items:\n"
            "  - x\n"
            "  - \"y z\"\n"
            "metadata:\n"
            "  stack: [any]\n"
            "  inner:\n"
            "    deep: 1\n"
            "note: value # trailing comment\n"
            "---\n"
            "# Title\n"
        )
        self.assertEqual(meta["name"], "demo-skill")
        self.assertIs(meta["flag"], True)
        self.assertEqual(meta["count"], 3)
        self.assertIsNone(meta["empty"])
        self.assertEqual(meta["quoted"], "a: b # not comment")
        self.assertEqual(meta["single"], "it's")
        self.assertEqual(meta["tags"], ["a", "b c", 1])
        self.assertEqual(meta["items"], ["x", "y z"])
        self.assertEqual(meta["metadata"], {"stack": ["any"], "inner": {"deep": 1}})
        self.assertEqual(meta["note"], "value")
        self.assertEqual(body, "# Title")

    def test_block_scalars(self):
        meta, _ = frontmatter.parse(
            "---\nliteral: |\n  line1\n  line2\n\nfolded: >\n  a\n  b\n\n  c\n---\n"
        )
        self.assertEqual(meta["literal"], "line1\nline2")
        self.assertEqual(meta["folded"], "a b\nc")

    def test_plain_continuation_lines(self):
        meta, _ = frontmatter.parse("---\ndescription: first\n  second\n---\n")
        self.assertEqual(meta["description"], "first second")

    def test_no_frontmatter(self):
        meta, body = frontmatter.parse("# hi\n")
        self.assertEqual(meta, {})
        self.assertEqual(body, "# hi\n")

    def test_errors_carry_line_numbers(self):
        cases = {
            "---\nname: a\n": 1,
            "---\nname: a\nname: b\n---\n": 3,
            "---\nnot a key line\n---\n": 2,
            "---\nx: \"open\n---\n": 2,
            "---\nx: [a, [b]]\n---\n": 2,
            "---\nx: {a: 1}\n---\n": 2,
        }
        for text, line in cases.items():
            with self.subTest(text=text):
                with self.assertRaises(FrontmatterError) as ctx:
                    frontmatter.parse(text)
                self.assertEqual(ctx.exception.line, line)

    def test_list_with_mapping_rejected(self):
        with self.assertRaises(FrontmatterError):
            frontmatter.parse("---\nitems:\n  - a\n  b: 1\n---\n")


if __name__ == "__main__":
    unittest.main()
