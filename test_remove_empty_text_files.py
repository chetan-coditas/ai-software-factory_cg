import io
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import remove_empty_text_files as cleanup

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "remove_empty_text_files.py"


class TestRemoveEmptyTextFiles(unittest.TestCase):
    def setUp(self):
        self._tmpdir = TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.tmp = Path(self._tmpdir.name).resolve()

    def write(self, relative, data):
        path = self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    # AC1 / AC2 / AC3 / AC4
    def test_zero_byte_txt_removed(self):
        path = self.write("empty.txt", b"")
        removed = cleanup.remove_empty_text_files(self.tmp)
        self.assertEqual(removed, [path])
        self.assertFalse(path.exists())

    def test_whitespace_only_txt_removed(self):
        for index, data in enumerate([b" ", b"\t\t", b"\n\n", b" \t\r\n ", b"\r\n"]):
            path = self.write("ws{}.txt".format(index), data)
            self.assertTrue(cleanup.is_empty_text_file(path))

    def test_whitespace_only_txt_actually_removed(self):
        path = self.write("ws.txt", b"  \t\r\n\n")
        cleanup.remove_empty_text_files(self.tmp)
        self.assertFalse(path.exists())

    def test_nonempty_preserved_byte_for_byte(self):
        path = self.write("full.txt", b"hello\n")
        removed = cleanup.remove_empty_text_files(self.tmp)
        self.assertEqual(removed, [])
        self.assertEqual(path.read_bytes(), b"hello\n")

    def test_nested_empty_removed_nested_nonempty_kept(self):
        empty = self.write("a/b/c/empty.txt", b"")
        full = self.write("a/b/full.txt", b"x")
        cleanup.remove_empty_text_files(self.tmp)
        self.assertFalse(empty.exists())
        self.assertEqual(full.read_bytes(), b"x")

    def test_case_insensitive_txt_extension(self):
        path = self.write("EMPTY.TXT", b"")
        cleanup.remove_empty_text_files(self.tmp)
        self.assertFalse(path.exists())

    def test_non_txt_empty_preserved(self):
        path = self.write("empty.md", b"")
        cleanup.remove_empty_text_files(self.tmp)
        self.assertTrue(path.exists())

    def test_directory_named_txt_preserved(self):
        directory = self.tmp / "x.txt"
        directory.mkdir()
        cleanup.remove_empty_text_files(self.tmp)
        self.assertTrue(directory.is_dir())

    def test_empty_txt_inside_git_preserved(self):
        path = self.write(".git/empty.txt", b"")
        cleanup.remove_empty_text_files(self.tmp)
        self.assertTrue(path.exists())

    def test_empty_directories_preserved(self):
        directory = self.tmp / "empty_dir"
        directory.mkdir()
        cleanup.remove_empty_text_files(self.tmp)
        self.assertTrue(directory.is_dir())

    def test_non_ascii_and_binary_content_preserved(self):
        path = self.write("binary.txt", b"\xff\x00hello")
        cleanup.remove_empty_text_files(self.tmp)
        self.assertTrue(path.exists())
        self.assertFalse(cleanup.is_empty_text_file(path))

    def test_symlink_preserved_and_target_untouched(self):
        target = self.write("real.md", b"")
        link = self.tmp / "link.txt"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("symlinks unavailable: {}".format(exc))
        cleanup.remove_empty_text_files(self.tmp)
        self.assertTrue(link.is_symlink())
        self.assertTrue(target.exists())

    # Chunk-boundary behaviour
    def test_large_whitespace_only_removed(self):
        path = self.write("large.txt", b" " * (64 * 1024 + 100))
        cleanup.remove_empty_text_files(self.tmp)
        self.assertFalse(path.exists())

    def test_content_after_first_chunk_preserved(self):
        path = self.write("large.txt", b" " * (64 * 1024 + 1) + b"x")
        cleanup.remove_empty_text_files(self.tmp)
        self.assertTrue(path.exists())

    # FR1: discovery is side-effect free
    def test_find_does_not_delete(self):
        path = self.write("empty.txt", b"")
        found = cleanup.find_empty_text_files(self.tmp)
        self.assertEqual(found, [path])
        self.assertTrue(path.exists())

    # FR3: validation before any deletion
    def test_missing_target_raises_and_deletes_nothing(self):
        keep = self.write("keep.txt", b"data")
        missing = self.tmp / "does-not-exist"
        with self.assertRaises(FileNotFoundError):
            cleanup.remove_empty_text_files(missing)
        with self.assertRaises(FileNotFoundError):
            cleanup.find_empty_text_files(missing)
        self.assertEqual(keep.read_bytes(), b"data")

    def test_file_as_target_rejected(self):
        path = self.write("file.txt", b"")
        with self.assertRaises(NotADirectoryError):
            cleanup.remove_empty_text_files(path)
        self.assertTrue(path.exists())

    def test_cli_invalid_target_exits_2(self):
        keep = self.write("keep.txt", b"")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cleanup.main([str(self.tmp / "missing")])
        self.assertEqual(code, 2)
        self.assertTrue(keep.exists())

    # FR5 / CLI reporting
    def test_cli_reports_removed_and_none_found(self):
        self.write("empty.txt", b"")
        self.write("full.txt", b"hi")
        out = io.StringIO()
        with redirect_stdout(out):
            code = cleanup.main([str(self.tmp)])
        self.assertEqual(code, 0)
        self.assertIn("Removed: empty.txt", out.getvalue())
        self.assertIn("Removed 1 empty text file(s).", out.getvalue())

        out = io.StringIO()
        with redirect_stdout(out):
            code = cleanup.main([str(self.tmp)])
        self.assertEqual(code, 0)
        self.assertIn("No empty text files found.", out.getvalue())

    def test_idempotent_second_run(self):
        self.write("empty.txt", b"")
        first = cleanup.remove_empty_text_files(self.tmp)
        second = cleanup.remove_empty_text_files(self.tmp)
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [])

    # FR4: runnable script against a temp dir
    def test_script_executable_via_subprocess(self):
        path = self.write("empty.txt", b"\n")
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.tmp)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(path.exists())
        self.assertIn("Removed: empty.txt", result.stdout)

    # Default target is the script's directory (tested on a copy, never
    # against the real workspace root)
    def test_default_target_is_script_directory(self):
        copied = self.tmp / "remove_empty_text_files.py"
        shutil.copyfile(str(SCRIPT), str(copied))
        path = self.write("empty.txt", b"")
        result = subprocess.run(
            [sys.executable, str(copied)],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
