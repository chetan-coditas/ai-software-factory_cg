import unittest

from greet import greet


class TestGreet(unittest.TestCase):
    def test_greet_normal_name(self):
        self.assertEqual(greet("Alice"), "Hello, Alice!")

    def test_greet_empty_string(self):
        self.assertEqual(greet(""), "Hello, !")


if __name__ == "__main__":
    unittest.main()
