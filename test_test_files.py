import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class TestTextFiles(unittest.TestCase):
    def test_a_txt_exists(self):
        self.assertTrue((ROOT / "a.txt").is_file())

    def test_b_txt_exists(self):
        self.assertTrue((ROOT / "b.txt").is_file())

    def test_a_txt_has_expected_nonempty_content(self):
        content = (ROOT / "a.txt").read_text(encoding="utf-8")
        self.assertTrue(content.strip())
        self.assertEqual(content.strip(), "Test file a")

    def test_b_txt_has_expected_nonempty_content(self):
        content = (ROOT / "b.txt").read_text(encoding="utf-8")
        self.assertTrue(content.strip())
        self.assertEqual(content.strip(), "Test file b")


if __name__ == "__main__":
    unittest.main()
