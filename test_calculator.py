import unittest

from calculator import add, subtract


class TestCalculator(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(1, 2), 3)
        self.assertEqual(add(0, 0), 0)

    def test_add_negative_numbers(self):
        self.assertEqual(add(-1, -2), -3)
        self.assertEqual(add(-1, 2), 1)
        self.assertEqual(add(1, -2), -1)

    def test_subtract(self):
        self.assertEqual(subtract(3, 2), 1)
        self.assertEqual(subtract(0, 0), 0)

    def test_subtract_negative_numbers(self):
        self.assertEqual(subtract(-1, -2), 1)
        self.assertEqual(subtract(-1, 2), -3)
        self.assertEqual(subtract(1, -2), 3)


if __name__ == "__main__":
    unittest.main()
