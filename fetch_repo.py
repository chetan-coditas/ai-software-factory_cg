"""Fetch (clone or fetch) a single Git repository.

Clones when the destination does not exist (or exists as an empty
directory); fetches into an existing local clone when the destination is
already a Git repository -- updating fetched references only, never the
working tree. Fetch updates ``refs/remotes/fetch-repo/*`` and ``FETCH_HEAD``
only; ``origin/*`` is intentionally not updated when fetching by URL.

Programmatic use: ``fetch_repo(url, destination=None, branch=None)``.
CLI use: ``python3 fetch_repo.py <url> [destination] [--branch <branch>]``.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

FETCH_REMOTE_NAMESPACE = "fetch-repo"


def _has_forbidden_chars(value):
    # type: (str) -> bool
    return any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _clean_url(url):
    # type: (object) -> str
    if isinstance(url, bytes):
        raise ValueError("URL must be a string, not bytes")
    try:
        url = os.fspath(url)
    except TypeError:
        raise ValueError("URL must be a string or path-like value")
    if not isinstance(url, str):
        raise ValueError("URL must be a string")
    url = url.strip()
    if not url:
        raise ValueError("URL must not be empty")
    if url.startswith("-"):
        raise ValueError("URL must not begin with '-'")
    if _has_forbidden_chars(url):
        raise ValueError("URL must not contain whitespace or control characters")
    return url


def _clean_branch(branch):
    # type: (object) -> Optional[str]
    if branch is None:
        return None
    if not isinstance(branch, str):
        raise ValueError("Branch must be a string")
    if not branch:
        raise ValueError("Branch must not be empty")
    if branch.startswith("-"):
        raise ValueError("Branch must not begin with '-'")
    if _has_forbidden_chars(branch):
        raise ValueError("Branch must not contain whitespace or control characters")
    if any(ch in branch for ch in "~^:?*[\\"):
        raise ValueError("Branch contains invalid characters")
    if ".." in branch:
        raise ValueError("Branch must not contain '..'")
    if branch.endswith("/") or branch.endswith(".lock"):
        raise ValueError("Branch must not end with '/' or '.lock'")
    return branch


def _derive_destination(url):
    # type: (str) -> Path
    stripped = url.rstrip("/")
    if "://" in stripped:
        name = urlparse(stripped).path.rsplit("/", 1)[-1]
    elif "/" in stripped:
        name = stripped.rsplit("/", 1)[-1]
        if ":" in name:
            name = name.rsplit(":", 1)[-1]
    elif ":" in stripped:
        name = stripped.rsplit(":", 1)[-1]
    else:
        name = stripped
    if name.endswith(".git"):
        name = name[:-4]
    if not name or name in (".", ".."):
        raise ValueError(
            "Could not derive a destination name from the URL; "
            "pass an explicit destination"
        )
    return Path.cwd() / name


def _is_git_repository(dest):
    # type: (Path) -> bool
    return (dest / ".git").exists()


def _ensure_git():
    # type: () -> str
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git executable not found on PATH")
    return git


def _run_git(command):
    # type: (list) -> None
    try:
        result = subprocess.run(
            command, shell=False, capture_output=True, text=True
        )
    except OSError as exc:
        raise RuntimeError("Failed to run git: {0}".format(exc))
    if result.returncode != 0:
        message = (result.stderr or "").strip()
        raise RuntimeError(
            "git command failed ({0}): {1}".format(command[0], message)
            if message
            else "git command failed ({0})".format(command[0])
        )


def _clone(git, url, dest, branch):
    # type: (str, str, Path, Optional[str]) -> str
    dest.parent.mkdir(parents=True, exist_ok=True)
    command = [git, "clone"]
    if branch is not None:
        command += ["--branch", branch]
    command += ["--", url, str(dest)]
    _run_git(command)
    return "cloned"


def _fetch(git, url, dest, branch):
    # type: (str, str, Path, Optional[str]) -> str
    if branch is not None:
        refspec = "+refs/heads/{0}:refs/remotes/{1}/{0}".format(
            branch, FETCH_REMOTE_NAMESPACE
        )
    else:
        refspec = "+refs/heads/*:refs/remotes/{0}/*".format(
            FETCH_REMOTE_NAMESPACE
        )
    command = [git, "-C", str(dest), "fetch", "--no-tags", url, refspec]
    _run_git(command)
    return "fetched"


def fetch_repo(url, destination=None, branch=None):
    # type: (object, object, object) -> Path
    """Clone or fetch the repository at *url* into *destination*.

    Returns the destination ``Path`` on success. Raises ``ValueError`` for
    invalid input or an unsafe destination, and ``RuntimeError`` when Git
    is unavailable or a Git operation fails.
    """
    clean_url = _clean_url(url)
    clean_branch = _clean_branch(branch)
    git = _ensure_git()

    if destination is None:
        dest = _derive_destination(clean_url).resolve()
    else:
        dest = Path(destination).resolve()

    if dest.exists():
        if not dest.is_dir():
            raise ValueError("Destination exists and is not a directory: {0}".format(dest))
        if _is_git_repository(dest):
            _fetch(git, clean_url, dest, clean_branch)
        elif any(dest.iterdir()):
            raise ValueError(
                "Destination is a non-empty directory that is not a git "
                "repository: {0}".format(dest)
            )
        else:
            _clone(git, clean_url, dest, clean_branch)
    else:
        _clone(git, clean_url, dest, clean_branch)
    return dest


def main(argv=None):
    # type: (Optional[list]) -> int
    parser = argparse.ArgumentParser(description="Clone or fetch a git repository.")
    parser.add_argument("url", help="Repository URL or local path")
    parser.add_argument(
        "destination", nargs="?", default=None, help="Destination directory"
    )
    parser.add_argument(
        "-b", "--branch", default=None, help="Branch to clone or fetch"
    )
    args = parser.parse_args(argv)

    try:
        was_clone = not (
            args.destination
            and _is_git_repository(Path(args.destination).resolve())
        )
        dest = fetch_repo(args.url, destination=args.destination, branch=args.branch)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    action = "Cloned" if was_clone else "Fetched"
    print("{0} into {1}".format(action, dest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
