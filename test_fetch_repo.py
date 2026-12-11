import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import fetch_repo as fr


def _git(cwd, *args):
    env = dict(os.environ)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    result = subprocess.run(
        ["git"] + list(args),
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise AssertionError(
            "git {0} failed in {1}: {2}".format(args, cwd, result.stderr)
        )
    return result.stdout.strip()


def _init_repo(path, branch="main"):
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-b", branch)
    _git(path, "config", "user.email", "test@example.com")
    _git(path, "config", "user.name", "Tester")
    (path / "file.txt").write_text("hello\n")
    _git(path, "add", "file.txt")
    _git(path, "commit", "-m", "initial")
    return path


def _run(*args, **kwargs):
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    return subprocess.run(*args, **kwargs)


class MockedGitTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _ok_result(self):
        return mock.Mock(returncode=0, stdout="", stderr="")

    def test_clone_argv_without_branch(self):
        dest = self.root / "dest"
        url = "https://example.com/repo.git"
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
             mock.patch.object(fr.subprocess, "run", return_value=self._ok_result()) as run:
            result = fr.fetch_repo(url, dest)
        self.assertEqual(result, dest.resolve())
        run.assert_called_once()
        self.assertEqual(
            run.call_args[0][0],
            ["/usr/bin/git", "clone", "--", url, str(dest.resolve())],
        )
        self.assertFalse(run.call_args[1].get("shell", False))

    def test_clone_argv_with_branch(self):
        dest = self.root / "dest"
        url = "https://example.com/repo.git"
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
             mock.patch.object(fr.subprocess, "run", return_value=self._ok_result()) as run:
            fr.fetch_repo(url, dest, branch="dev")
        self.assertEqual(
            run.call_args[0][0],
            ["/usr/bin/git", "clone", "--branch", "dev", "--", url, str(dest.resolve())],
        )

    def test_fetch_argv_without_branch(self):
        dest = self.root / "dest"
        (dest / ".git").mkdir(parents=True)
        url = "https://example.com/repo.git"
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
             mock.patch.object(fr.subprocess, "run", return_value=self._ok_result()) as run:
            fr.fetch_repo(url, dest)
        self.assertEqual(
            run.call_args[0][0],
            ["/usr/bin/git", "-C", str(dest.resolve()), "fetch", "--no-tags",
             url, "+refs/heads/*:refs/remotes/fetch-repo/*"],
        )

    def test_fetch_argv_with_branch(self):
        dest = self.root / "dest"
        (dest / ".git").mkdir(parents=True)
        url = "https://example.com/repo.git"
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
             mock.patch.object(fr.subprocess, "run", return_value=self._ok_result()) as run:
            fr.fetch_repo(url, dest, branch="feature/x")
        self.assertEqual(
            run.call_args[0][0],
            ["/usr/bin/git", "-C", str(dest.resolve()), "fetch", "--no-tags",
             url, "+refs/heads/feature/x:refs/remotes/fetch-repo/feature/x"],
        )

    def test_missing_git_raises_runtime_error_without_subprocess(self):
        with mock.patch.object(fr.shutil, "which", return_value=None), \
             mock.patch.object(fr.subprocess, "run") as run:
            with self.assertRaises(RuntimeError):
                fr.fetch_repo("https://example.com/repo.git", self.root / "dest")
        run.assert_not_called()

    def test_git_failure_raises_runtime_error_with_stderr(self):
        failed = mock.Mock(returncode=128, stdout="", stderr="fatal: boom\n")
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
             mock.patch.object(fr.subprocess, "run", return_value=failed):
            with self.assertRaises(RuntimeError) as ctx:
                fr.fetch_repo("https://example.com/repo.git", self.root / "dest")
        self.assertIn("fatal: boom", str(ctx.exception))

    def test_oserror_raises_runtime_error(self):
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
             mock.patch.object(fr.subprocess, "run", side_effect=OSError("nope")):
            with self.assertRaises(RuntimeError):
                fr.fetch_repo("https://example.com/repo.git", self.root / "dest")

    def test_invalid_urls_raise_value_error_without_subprocess(self):
        bad_urls = ["", "   ", "-oProxyCommand=evil", "https://exa mple.com/repo.git",
                    "https://example.com/repo\x01.git"]
        for url in bad_urls:
            with self.subTest(url=url):
                with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
                     mock.patch.object(fr.subprocess, "run") as run:
                    with self.assertRaises(ValueError):
                        fr.fetch_repo(url, self.root / "dest")
                run.assert_not_called()

    def test_invalid_branches_raise_value_error_without_subprocess(self):
        bad_branches = ["", "-evil", "bad branch", "bad\x01branch", "..", "a..b",
                        "a~b", "a^b", "a:b", "a?b", "a*b", "a[b", "a\\b",
                        "trailing/", "x.lock"]
        for branch in bad_branches:
            with self.subTest(branch=branch):
                with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
                     mock.patch.object(fr.subprocess, "run") as run:
                    with self.assertRaises(ValueError):
                        fr.fetch_repo("https://example.com/repo.git",
                                      self.root / "dest", branch=branch)
                run.assert_not_called()

    def test_destination_is_file_raises_value_error_without_subprocess(self):
        dest = self.root / "afile"
        dest.write_text("data")
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
             mock.patch.object(fr.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                fr.fetch_repo("https://example.com/repo.git", dest)
        run.assert_not_called()

    def test_nonempty_non_git_destination_raises_and_preserves_files(self):
        dest = self.root / "occupied"
        dest.mkdir()
        keep = dest / "keep.txt"
        keep.write_bytes(b"precious\x00bytes")
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"), \
             mock.patch.object(fr.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                fr.fetch_repo("https://example.com/repo.git", dest)
        run.assert_not_called()
        self.assertEqual(keep.read_bytes(), b"precious\x00bytes")

    def test_bytes_url_rejected(self):
        with self.assertRaises(ValueError):
            fr.fetch_repo(b"https://example.com/repo.git", self.root / "dest")

    def test_underivable_destination_raises(self):
        with mock.patch.object(fr.shutil, "which", return_value="/usr/bin/git"):
            with self.assertRaises(ValueError):
                fr.fetch_repo("https://example.com/.git")


class IntegrationTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = _init_repo(self.root / "src")

    def test_clone(self):
        dest = self.root / "clone"
        result = fr.fetch_repo(str(self.src), dest)
        self.assertEqual(result, dest.resolve())
        self.assertTrue((dest / ".git").exists())
        self.assertEqual((dest / "file.txt").read_text(), "hello\n")
        self.assertEqual(
            _git(dest, "rev-parse", "HEAD"),
            _git(self.src, "rev-parse", "HEAD"),
        )

    def test_clone_with_branch_checks_out_branch(self):
        _git(self.src, "checkout", "-b", "feature")
        (self.src / "feature.txt").write_text("feat\n")
        _git(self.src, "add", "feature.txt")
        _git(self.src, "commit", "-m", "feature commit")
        _git(self.src, "checkout", "main")
        dest = self.root / "clone-feature"
        fr.fetch_repo(str(self.src), dest, branch="feature")
        self.assertEqual(_git(dest, "branch", "--show-current"), "feature")
        self.assertEqual((dest / "feature.txt").read_text(), "feat\n")

    def test_clone_into_existing_empty_directory(self):
        dest = self.root / "empty"
        dest.mkdir()
        fr.fetch_repo(str(self.src), dest)
        self.assertTrue((dest / "file.txt").exists())

    def test_default_destination_derived_from_url(self):
        cwd = os.getcwd()
        os.chdir(str(self.root))
        self.addCleanup(os.chdir, cwd)
        result = fr.fetch_repo(str(self.src))
        expected = (self.root / "src").resolve()
        self.assertEqual(result, expected)
        self.assertTrue((expected / "file.txt").exists())

    def test_fetch_updates_fetch_repo_refs_not_working_tree_or_origin(self):
        dest = self.root / "clone"
        _run(["git", "clone", str(self.src), str(dest)], check=True)
        origin_before = _git(dest, "rev-parse", "refs/remotes/origin/main")

        (self.src / "file.txt").write_text("updated\n")
        _git(self.src, "add", "file.txt")
        _git(self.src, "commit", "-m", "second")
        new_head = _git(self.src, "rev-parse", "HEAD")

        fr.fetch_repo(str(self.src), dest)

        self.assertEqual((dest / "file.txt").read_text(), "hello\n")
        self.assertEqual(
            _git(dest, "rev-parse", "refs/remotes/fetch-repo/main"), new_head
        )
        self.assertEqual(_git(dest, "rev-parse", "FETCH_HEAD"), new_head)
        self.assertEqual(
            _git(dest, "rev-parse", "refs/remotes/origin/main"), origin_before
        )
        self.assertNotEqual(origin_before, new_head)

    def test_fetch_with_branch_updates_only_that_ref(self):
        _git(self.src, "checkout", "-b", "dev")
        (self.src / "dev.txt").write_text("dev\n")
        _git(self.src, "add", "dev.txt")
        _git(self.src, "commit", "-m", "dev commit")
        _git(self.src, "checkout", "main")

        dest = self.root / "clone"
        _run(["git", "clone", str(self.src), str(dest)], check=True)
        fr.fetch_repo(str(self.src), dest, branch="dev")

        self.assertEqual(
            _git(dest, "rev-parse", "refs/remotes/fetch-repo/dev"),
            _git(self.src, "rev-parse", "refs/heads/dev"),
        )
        with self.assertRaises(AssertionError):
            _git(dest, "rev-parse", "--verify", "refs/remotes/fetch-repo/main")
        self.assertFalse((dest / "dev.txt").exists())

    def test_second_call_succeeds_as_fetch_and_preserves_tree(self):
        dest = self.root / "clone"
        fr.fetch_repo(str(self.src), dest)
        fr.fetch_repo(str(self.src), dest)
        self.assertEqual((dest / "file.txt").read_text(), "hello\n")


class CliTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = _init_repo(self.root / "src")

    def _main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = fr.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_main_clone_returns_zero_and_prints_destination(self):
        dest = self.root / "clone"
        code, out, _ = self._main([str(self.src), str(dest)])
        self.assertEqual(code, 0)
        self.assertIn(str(dest.resolve()), out)
        self.assertTrue((dest / "file.txt").exists())

    def test_main_branch_variant(self):
        _git(self.src, "checkout", "-b", "topic")
        _git(self.src, "checkout", "main")
        dest = self.root / "clone-topic"
        code, _, _ = self._main([str(self.src), str(dest), "--branch", "topic"])
        self.assertEqual(code, 0)
        self.assertEqual(_git(dest, "branch", "--show-current"), "topic")

    def test_main_fetch_reports_fetched(self):
        dest = self.root / "clone"
        _run(["git", "clone", str(self.src), str(dest)], check=True)
        code, out, _ = self._main([str(self.src), str(dest)])
        self.assertEqual(code, 0)
        self.assertIn("Fetched into", out)

    def test_main_invalid_url_returns_2(self):
        code, _, _ = self._main([""])
        self.assertEqual(code, 2)
        # A leading-dash URL is rejected by argparse itself (exit 2).
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ctx:
                fr.main(["-evil"])
        self.assertEqual(ctx.exception.code, 2)

    def test_main_failing_git_returns_1(self):
        code, _, err = self._main([str(self.root / "nonexistent"), str(self.root / "d")])
        self.assertEqual(code, 1)
        self.assertTrue(err.strip())

    def test_script_smoke(self):
        script = Path(__file__).with_name("fetch_repo.py")
        dest = self.root / "script-clone"
        result = _run([sys.executable, str(script), str(self.src), str(dest)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((dest / "file.txt").exists())


if __name__ == "__main__":
    unittest.main()
