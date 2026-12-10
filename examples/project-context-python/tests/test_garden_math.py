import unittest
from src.garden_math import bed_area


class GardenMathTest(unittest.TestCase):
    def test_area(self):
        self.assertEqual(bed_area(2, 3), 6)

    def test_zero(self):
        self.assertEqual(bed_area(0, 3), 0)

    @unittest.skip("示例：人工确认是否支持小数")
    def test_decimal(self):
        self.assertEqual(bed_area(1.5, 2), 3)


if __name__ == "__main__":
    unittest.main()
