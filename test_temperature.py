import unittest

from temperature import celsius_to_fahrenheit


class TestCelsiusToFahrenheit(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(celsius_to_fahrenheit(0), 32)

    def test_boiling_point(self):
        self.assertEqual(celsius_to_fahrenheit(100), 212)

    def test_negative(self):
        self.assertEqual(celsius_to_fahrenheit(-40), -40)


if __name__ == "__main__":
    unittest.main()
