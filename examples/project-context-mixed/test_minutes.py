import unittest

from minutes import report


class ReadingTest(unittest.TestCase):
    def test_whole_minutes(self):
        self.assertEqual(report(60), {"minutes": 1})
