"""Remove empty (zero-byte or whitespace-only) ``.txt`` files.

Single stdlib-only utility implementing
``SF_PLAN_remove-empty-text-files-6b2dd4.md``:

* recursively scans a target directory (the script's directory by default),
  pruning excluded VCS/tool-internal directories and never following symlinks;
* positively identifies regular ``.txt`` files (case-insensitive) that are
  zero bytes or contain only ASCII whitespace, via a fail-closed chunked
  binary scan (any doubt preserves the file);
* permanently deletes only those files, re-checking each one immediately
  before unlinking it.

Exposed both as importable functions (:func:`is_empty_text_file`,
:func:`find_empty_text_files`, :func:`remove_empty_text_files`) and as a
CLI (``main()`` / script execution).
"""

import argparse
import os
import sys
import warnings
from pathlib import Path
from typing import List, Tuple

# Directory names pruned (never descended into) at any depth below the target.
EXCLUDED_DIR_NAMES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".venv",
        "venv",
        ".tox",
        ".pytest_cache",
        ".mypy_cache",
        "node_modules",
    }
)

# Size of each binary read chunk used by the whitespace scan.
CHUNK_SIZE = 64 * 1024

# ASCII whitespace byte set (same set bytes.strip() removes): space, \t, \n,
# \r, \v, \f. Any byte outside this set makes a file non-empty.
_WHITESPACE_BYTES = b" \t\n\r\v\f"


def _default_target() -> Path:
    """Directory containing this script (the default scan root)."""
    return Path(__file__).resolve().parent


def _validate_target(target) -> Path:
    """Resolve ``target`` and validate it before any scanning or deletion.

    Raises:
        FileNotFoundError: if the target does not exist.
        NotADirectoryError: if the target exists but is not a directory.
    """
    resolved = Path(target).resolve()
    if not resolved.exists():
        raise FileNotFoundError("target does not exist: {}".format(resolved))
    if not resolved.is_dir():
        raise NotADirectoryError("target is not a directory: {}".format(resolved))
    return resolved


def is_empty_text_file(path) -> bool:
    """Return True only if ``path`` is positively proven empty.

    "Empty" means zero bytes or only ASCII whitespace bytes. The file is
    read in binary chunks, exiting early at the first non-whitespace byte,
    so non-UTF-8 content is preserved without decoding errors and large
    files are never loaded whole.

    Raises:
        OSError: if the file cannot be read (caller decides; the cleanup
            routines treat this fail-closed as "not removable").
    """
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                return True
            if chunk.strip(_WHITESPACE_BYTES):
                return False


def _is_candidate(path) -> bool:
    """True if ``path`` is a ``.txt`` regular file that is not a symlink."""
    if not path.name.lower().endswith(".txt"):
        return False
    if path.is_symlink():
        return False
    return path.is_file()


def find_empty_text_files(target=None, _scan_errors=None) -> List[Path]:
    """Find empty ``.txt`` files under ``target`` without mutating anything.

    ``target`` defaults to the script's directory. Invalid targets raise
    ``FileNotFoundError``/``NotADirectoryError`` before any walk. Files
    that error during classification are skipped (fail-closed: never
    returned, hence never deleted). Scan errors (unreadable subdirectories
    or files) are appended to ``_scan_errors`` when that list is supplied
    (internal use by the removal/CLI paths, which report them); otherwise
    each is reported as a ``UserWarning`` so an incomplete scan is never
    silent. Returns absolute paths, sorted.
    """
    resolved = _validate_target(_default_target() if target is None else target)
    scan_errors = _scan_errors if _scan_errors is not None else []
    found = []

    def _on_scan_error(exc):
        # os.walk reports unreadable directories here instead of raising;
        # collect (never swallow) so callers can surface the gap.
        filename = getattr(exc, "filename", None)
        scan_errors.append((Path(filename) if filename else resolved, exc))

    for dirpath, dirnames, filenames in os.walk(
        str(resolved),
        topdown=True,
        followlinks=False,
        onerror=_on_scan_error,
    ):
        # Prune in-place (sorted, deterministic): excluded names at any
        # depth and symlinked directories are never descended into. The
        # explicitly passed root itself is always scanned.
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in EXCLUDED_DIR_NAMES
            and not Path(dirpath, name).is_symlink()
        )
        for name in sorted(filenames):
            candidate = Path(dirpath, name)
            if not _is_candidate(candidate):
                continue
            try:
                if is_empty_text_file(candidate):
                    found.append(candidate)
            except OSError as exc:
                # Fail-closed: an unreadable file is never removable.
                scan_errors.append((candidate, exc))
                continue
    if _scan_errors is None:
        for path, exc in scan_errors:
            warnings.warn(
                "could not scan {}: {}".format(path, exc),
                UserWarning,
                stacklevel=2,
            )
    return sorted(found)


def _remove_empty_text_files_impl(
    target,
) -> Tuple[List[Path], List[Tuple[Path, OSError]], List[Tuple[Path, OSError]]]:
    """Validate, discover, re-check and delete.

    Returns ``(removed, failures, scan_errors)``. Validation errors
    propagate before anything is deleted. Per-file failures (raced
    away, unreadable at re-check, unlink errors) and scan errors
    (unreadable subdirectories/files during discovery) are collected
    separately and do not abort the batch.
    """
    resolved = _validate_target(target)
    removed = []
    failures = []
    scan_errors = []
    for candidate in find_empty_text_files(resolved, _scan_errors=scan_errors):
        try:
            # Immediate re-check closes the TOCTOU window between
            # discovery and deletion; also refuse if the path is no
            # longer a regular, non-symlink file.
            if candidate.is_symlink() or not candidate.is_file():
                failures.append(
                    (
                        candidate,
                        OSError("no longer a regular non-symlink file"),
                    )
                )
                continue
            if not is_empty_text_file(candidate):
                # Gained content since discovery: preserve it.
                continue
            candidate.unlink()
        except OSError as exc:
            failures.append((candidate, exc))
            continue
        removed.append(candidate)
    return removed, failures, scan_errors


def remove_empty_text_files(target=None) -> List[Path]:
    """Delete empty ``.txt`` files under ``target`` (default: script dir).

    Returns the paths actually removed. Raises ``FileNotFoundError`` /
    ``NotADirectoryError`` for an invalid target (nothing deleted in that
    case). Per-file failures and scan errors are skipped rather than
    fatal to the batch and are each reported as a ``UserWarning``
    (plan §4.2: "skipped and reported"), so API callers never see a
    silent partial failure.
    """
    resolved = _default_target() if target is None else target
    removed, failures, scan_errors = _remove_empty_text_files_impl(resolved)
    for path, exc in scan_errors:
        warnings.warn(
            "could not scan {}: {}".format(path, exc),
            UserWarning,
            stacklevel=2,
        )
    for path, exc in failures:
        warnings.warn(
            "failed to remove {}: {}".format(path, exc),
            UserWarning,
            stacklevel=2,
        )
    return removed


def _display_path(path, target) -> str:
    """Path relative to ``target`` when possible, else absolute."""
    try:
        return str(path.relative_to(target))
    except ValueError:
        return str(path)


def main(argv=None) -> int:
    """CLI entry point: ``remove_empty_text_files.py [target]``.

    Exit codes: 0 = success (including nothing found), 1 = completed
    with per-file removal failures and/or scan errors (e.g. an
    unreadable subdirectory), 2 = invalid/missing target
    (nothing deleted).
    """
    parser = argparse.ArgumentParser(
        prog="remove_empty_text_files.py",
        description=(
            "Recursively remove empty (zero-byte or whitespace-only) "
            ".txt files under TARGET (default: the directory containing "
            "this script)."
        ),
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=None,
        help=(
            "directory to scan (default: directory containing this script)"
        ),
    )
    args = parser.parse_args(argv)

    target = _default_target() if args.target is None else Path(args.target)
    try:
        resolved = _validate_target(target)
    except (FileNotFoundError, NotADirectoryError) as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 2

    try:
        removed, failures, scan_errors = _remove_empty_text_files_impl(resolved)
    except (FileNotFoundError, NotADirectoryError) as exc:
        # The target vanished (or was replaced) between the validation
        # above and the re-validation inside the implementation.
        print("Error: {}".format(exc), file=sys.stderr)
        return 2

    for path in removed:
        print("Removed: {}".format(_display_path(path, resolved)))
    if removed:
        print("Removed {} empty text file(s).".format(len(removed)))
    else:
        print("No empty text files found.")

    for path, exc in scan_errors:
        print(
            "Warning: could not scan {}: {}".format(
                _display_path(path, resolved), exc
            ),
            file=sys.stderr,
        )
    for path, exc in failures:
        print(
            "Warning: failed to remove {}: {}".format(
                _display_path(path, resolved), exc
            ),
            file=sys.stderr,
        )
    return 1 if (failures or scan_errors) else 0


if __name__ == "__main__":
    raise SystemExit(main())
