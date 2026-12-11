# Technical Design — Remove Empty Text Files

## 1. Summary

Deliver one new, stdlib-only Python utility, `remove_empty_text_files.py`, at the
repository root. It recursively scans a target directory (the workspace root by
default, or an optional argument), positively identifies regular `.txt` files
(case-insensitive) containing zero bytes or only whitespace, permanently deletes
only those files, preserves every other file byte-for-byte, and reports what was
removed. The same logic is exposed programmatically (importable functions) and
via the command line (`main()` / script execution).

This document is the Architect-stage output only. No implementation is written
in this stage; only this plan file is created.

> **Implementation status:** `remove_empty_text_files.py` (the deliverable in
> §4) and its tests in `test_remove_empty_text_files.py` were added in
> subsequent commits. The fail-closed `OSError` handling, invalid-target
> handling, and per-file failure isolation designed below are implemented
> there and covered by those tests.

## 2. Verified Current State (grounding)

- Repository root contains `a.txt` and `b.txt` (12 bytes each, contents
  `Test file a\n` / `Test file b\n`), `calculator.py`, `temperature.py`,
  `test_calculator.py`, `test_temperature.py`, `test_test_files.py`, `README.md`,
  and prior `SF_PLAN_*.md` files. No `remove_empty_text_files.py` exists yet.
- `test_test_files.py:15-22` asserts both text files are non-empty via
  `content.strip()` truthiness and exact stripped content (`Test file a` /
  `Test file b`). This is the codebase's existing notion of "non-empty" that the
  BA definition (zero bytes or whitespace-only) deliberately matches.
- Existing code style: plain Python modules at the root, `pathlib.Path`,
  `unittest` tests (`from pathlib import Path`, `Path(__file__)`-anchored roots).
  No `pyproject.toml`, package layout, or third-party dependencies exist.
- Interpreter on this machine: Python 3.9.6 — implementation must avoid
  3.10+-only syntax (e.g. bare `X | Y` annotations, `match`).

## 3. Requirements Trace

| Requirement | Design component (see §4) |
|---|---|
| FR1 Discover empty `.txt` files recursively | `find_empty_text_files()` + `is_empty_text_file()` |
| FR2 Permanently delete identified files | `remove_empty_text_files()` (re-check, then `unlink()`) |
| FR3 Default workspace root; optional target argument; missing target ⇒ error, delete nothing | Target resolution/validation before any walk or deletion; CLI positional `target` |
| FR4 Runnable script at root + importable/programmatic use | Single module: public functions + `main(argv=None)` + `__main__` guard |
| FR5 Report removed files, or that none were found | `main()` stdout reporting (§4.4) |
| AC1 zero-byte removed; AC2 whitespace-only removed; AC3 non-empty preserved (incl. `a.txt`, `b.txt`); AC4 nested empty `.txt` removed | Chunked whitespace scan, recursive walk, fail-closed preservation (§4.2–4.3); §6 test matrix |

## 4. Component / File-Level Approach

### 4.1 Files

| File | Action in implementation stage | Purpose |
|---|---|---|
| `remove_empty_text_files.py` | **Create** (only deliverable) | CLI + importable cleanup utility |
| `test_remove_empty_text_files.py` | **Create** (tests) | `unittest` coverage against temporary fixtures only — never the real workspace root |
| `a.txt`, `b.txt` | Untouched | Must survive byte-for-byte (AC3); guarded by existing `test_test_files.py` |
| All other existing files | Untouched | No renames, edits, or deletions |

No new directories, dependencies, config files, or entry points.

### 4.2 Module structure — `remove_empty_text_files.py`

Single module, four responsibilities, stdlib only (`argparse`, `os`, `sys`,
`pathlib.Path`):

| Component | Responsibility | Contract |
|---|---|---|
| Constants | `EXCLUDED_DIR_NAMES` (frozenset), chunk size, whitespace byte set | Module-level, documented |
| `is_empty_text_file(path) -> bool` | Pure classification of one candidate file | Raises `OSError` on unreadable file (caller decides); `True` only when positively proven empty |
| `find_empty_text_files(target) -> list[Path]` | Validate target; recursive walk with pruning; sorted result; **no mutation** | Raises `FileNotFoundError` / `NotADirectoryError` for invalid target; skips (never returns) files that error during classification |
| `remove_empty_text_files(target=None) -> list[Path]` | Orchestrates FR2 via an internal helper returning `(removed, failures)` | Returns paths actually removed; validation errors propagate before anything is deleted; per-file failures are skipped and reported, not fatal to the batch |
| `main(argv=None) -> int` | CLI adapter: argument parsing, reporting, exit codes | `0` success (incl. nothing found); `2` invalid/missing target (nothing deleted); `1` completed with per-file failures |
| `if __name__ == "__main__":` guard | `raise SystemExit(main())` | Script execution (FR4) |

Internal helper: discovery and deletion are separated so discovery is testable
and side-effect-free, and so the CLI can distinguish "removed" from "failed"
for its exit code while the public function returns just the removed list.

### 4.3 Core algorithms and locked decisions

**D1 — Traversal: `os.walk` with pruning, not `rglob`.**
Walk top-down with `followlinks=False`; at each level, sort directory and file
names (deterministic reporting) and prune excluded directories in-place from
`dirnames` so they are never descended into (also avoids huge vendor trees).
Symlinked directories are removed from `dirnames` explicitly and never followed.
`EXCLUDED_DIR_NAMES` (matched by name at any depth, subdirectories only — an
explicitly passed target root is always scanned even if so named):
`.git`, `.hg`, `.svn`, `__pycache__`, `.venv`, `venv`, `.tox`, `.pytest_cache`,
`.mypy_cache`, `node_modules`. This satisfies "excluding `.git/` and other
VCS/tool-internal directories" with an explicit, reviewable list.

**D2 — "Text file": literal name test + regular-file test.**
A candidate must (a) have `path.name.lower().endswith(".txt")` — matching the
BA wording exactly, catching `.TXT` and nested names alike — and (b) be a
regular file that is not a symlink (`is_file()` and not `is_symlink()`).
Consequences, all intended: a directory named `foo.txt` is preserved (and
walked into, not deleted); symlinks are never followed or unlinked (their
targets are never at risk); non-`.txt` files (e.g. empty `.md`) are preserved.

**D3 — "Empty": fail-closed chunked binary whitespace scan.**
Open the candidate in binary mode and scan in chunks (e.g. 64 KiB), exiting
early at the first byte outside the ASCII whitespace set
(space, `\t`, `\n`, `\r`, `\v`, `\f` — the `bytes.strip()` set, hence CRLF is
whitespace and semantics align with `content.strip()` in `test_test_files.py`).
Zero chunks read (zero-byte file) ⇒ empty; EOF with no non-whitespace byte ⇒
empty; any non-whitespace byte ⇒ non-empty. Rationale over `read_text()`:
no UnicodeDecodeError on non-UTF-8 `.txt` files (any non-ASCII byte is
non-whitespace ⇒ preserved), no whole-file memory load for large logs, and a
single definition independent of locale/encoding.
Known, accepted edge: a file containing *only* non-ASCII Unicode whitespace
(e.g. U+00A0) counts as non-empty and is preserved — consistent with the BA's
"spaces, tabs, and newlines" wording and with fail-closed deletion.
Any `OSError` during classification ⇒ not removable (preserved), never deleted
on suspicion.

**D4 — Delete only after immediate re-check.**
Deletion is permanent (no trash), so immediately before unlinking each
candidate, re-run the emptiness check to close the TOCTOU window in which a
file gained content between discovery and deletion. Unlink via
`Path.unlink()`; `FileNotFoundError` (raced away) and other `OSError`s are
recorded as per-file failures and the batch continues. Empty directories are
never removed (no `rmdir` anywhere). Single-threaded, sequential — no
parallelism needed for a destructive sequential operation.

**D5 — Target resolution.**
Default target = the directory containing the script
(`Path(__file__).resolve().parent`), matching the `ROOT` convention already
used in `test_test_files.py` and guaranteeing "workspace root" regardless of
the caller's cwd — the safe choice for a destructive tool invoked by absolute
path from elsewhere. Optional positional CLI argument `target` (and the
function parameter) overrides it. The target is resolved once, then validated
(exists and is a directory) **before** any scanning or deletion; invalid ⇒
`FileNotFoundError`/`NotADirectoryError` from the API, stderr message +
exit `2` from the CLI, and nothing is deleted (FR3).

**D6 — Reporting (FR5).**
`main()` prints to stdout, in sorted order, one `Removed: <path>` line per
file (path shown relative to the target when possible, for readability;
absolute resolved paths are used internally), then a summary line
`Removed N empty text file(s).`; when nothing matches it prints
`No empty text files found.` Warnings/errors go to stderr. Exact wording is
not specified by the BA; this format is locked here so tests can assert it.

**D7 — Idempotency.**
A second run finds nothing, reports "none found", exits `0`, deletes nothing.

### 4.4 Execution flow

```mermaid
flowchart TD
    A[Validate + resolve target] -->|missing / not a directory| B[Error to stderr, exit 2, delete nothing]
    A -->|valid| C[os.walk recursively, prune excluded dirs, sorted]
    C --> D{Candidate: .txt name, regular file, not symlink?}
    D -->|no| C
    D -->|yes| E[Chunked whitespace scan]
    E -->|non-whitespace byte or read error| F[Preserve]
    E -->|zero bytes / whitespace only| G[Re-check, then unlink]
    G --> H[Collect removed + failures]
    F --> H
    H --> I[Report stdout / stderr, exit 0 or 1]
```

Text fallback: validate target → walk (pruning excluded dirs) → filter `.txt`
regular non-symlink files → chunked whitespace scan → whitespace-only files are
re-checked and unlinked → removed/failed lists reported with exit code.

## 5. Technology Choices

- **Python standard library only** (`argparse`, `os`, `pathlib`, `sys`): matches
  the existing codebase (`test_test_files.py` uses `pathlib` + `unittest`),
  zero new dependencies, nothing to install or configure.
- **Binary chunked reading** instead of text reading: encoding-independent,
  memory-bounded, early-exit (§4.3 D3).
- **`os.walk` over `Path.rglob`**: explicit in-place pruning of excluded and
  symlinked directories, deterministic sorted order, no descent into `.git`.
- **`unittest` + `tempfile.TemporaryDirectory`** for tests, consistent with the
  existing test style; one subprocess smoke test (`sys.executable` + script
  path + temp target) to prove FR4 runnability.
- **Compatibility floor: Python 3.9** (verified on this machine). Use
  `typing.List/Optional` or deferred annotations; no 3.10+ syntax.

## 6. Implementation Plan

1. **Preconditions**
   - Confirm `remove_empty_text_files.py` does not yet exist (no overwrite).
   - Baseline: record contents of `a.txt`/`b.txt`; run existing tests
     (`python3 -m unittest discover`) green before changes.
2. **Scaffold `remove_empty_text_files.py`**
   - Constants (`EXCLUDED_DIR_NAMES`, chunk size, whitespace set).
   - Target validation helper (raise before any mutation — D5).
   - `is_empty_text_file()` per D3.
3. **Discovery + removal (FR1/FR2)**
   - `find_empty_text_files()` per D1/D2 (pruning walk, sorted, no mutation,
     classification errors skipped fail-closed).
   - `remove_empty_text_files()` per D4 (immediate re-check, per-file failure
     isolation, no directory removal).
4. **CLI (FR3/FR4/FR5)**
   - `argparse` with one optional positional `target`; default = script dir.
   - `main(argv=None) -> int` with D5/D6 exit codes and reporting;
     `__main__` guard raising `SystemExit(main())`.
5. **Tests — `test_remove_empty_text_files.py`** (temp fixtures only; the real
   workspace root is never a cleanup target in tests):
   - AC1: zero-byte `.txt` removed. AC2: whitespace-only (spaces/tabs/`\n`/`\r\n`)
     removed. AC3: non-empty preserved byte-for-byte (assert exact bytes);
     plus regression that existing `test_test_files.py` still passes.
   - AC4: empty `.txt` in nested subdirectories removed; nested non-empty kept.
   - Case-insensitivity: empty `.TXT` removed. Non-`.txt` empty file preserved.
     Directory named `x.txt` preserved. Empty `.txt` inside a `.git/` subdir
     preserved (pruning). Empty directories preserved.
   - FR3: missing target raises / CLI exits `2` and deletes nothing;
     file-as-target rejected. FR5/CLI: `main([target])` output lists removed
     paths; no-match run prints "none found" and exits `0`.
   - Idempotency: second run removes nothing, exits `0`.
   - Programmatic API: `remove_empty_text_files(tmp)` returns removed list.
   - Runnable deliverable: one subprocess run of the script against a temp dir.
   - Default-target behaviour tested only via a *copied* script inside a temp
     fixture (script-dir == fixture), never against the real root.
   - Large-file sanity: a multi-chunk whitespace-only file is removed and a
     file with content only in a later chunk is preserved (chunk-boundary).
6. **Verification**
   - `python3 -m py_compile remove_empty_text_files.py test_remove_empty_text_files.py`
   - `python3 -m unittest discover` — all suites green, incl. existing tests.
   - Manual smoke against a throwaway temp fixture (not the workspace root);
     confirm a second run reports none found.
   - `git status --short`: only the two new files untracked; no modifications
     to tracked files; `a.txt`/`b.txt` untouched.
7. **Rollback**
   - Code rollback is trivial: delete the two new files (nothing tracked was
     modified). Deleted empty files are irreversible by design — mitigated by
     D3/D4 (positive proof + immediate re-check + fail-closed errors); tracked
     files, if ever affected, remain restorable via `git`.

## 7. Constraints

- **Deletion is permanent** (no trash/recycle, no undo in v1) — hence
  fail-closed classification everywhere: only positively-proven-empty regular
  `.txt` files are ever unlinked; any doubt preserves the file.
- **Scope is exactly**: regular files whose names end in `.txt`
  (case-insensitive), recursively under the target, minus excluded directory
  names. Non-`.txt` files, directories (even empty, even named `*.txt`), and
  symlinks are never deleted.
- **Single new deliverable file** at the workspace root, stdlib-only,
  Python ≥3.9 compatible; importable and runnable; optional target argument;
  missing/invalid target deletes nothing.
- **`a.txt`/`b.txt` and all existing files must not change** — byte-for-byte.
- **Out of scope for v1:** `--dry-run` flag, trash semantics, logging framework,
  config file, empty-directory removal, parallel execution, non-`.txt`
  extensions. (A future dry-run can reuse `find_empty_text_files()` unchanged.)
- **Accepted edge semantics** (locked, not open for implementer discretion):
  ASCII-whitespace definition (D3, incl. the U+00A0 preservation edge);
  excluded-dir list (D1); script-dir default target (D5); exit codes
  `0/1/2` (D6); report wording (D6).

## 8. Risks

- **Riskiest part — irreversible false-positive deletion.** The only
  consequential failure is deleting a file that is not actually empty (or
  scanning the wrong tree), since removal is permanent and untracked empty
  files cannot be restored. Mitigations are structural, not procedural:
  positive-proof binary scan with early exit (D3), regular-file/non-symlink
  restriction (D2), validation before any mutation (D5), immediate re-check
  before each `unlink()` (D4), pruned VCS/tool directories (D1), and
  fail-closed handling of every read/classification error. Residual risk is
  limited to the accepted Unicode-whitespace edge (preservation, i.e. the
  safe direction) and adversarial mid-run mutation of a file after its
  re-check, which no non-locking design can fully exclude.
- **Wrong-root execution:** default target is the script's directory, so
  invoking the script by absolute path from an unrelated cwd still cleans the
  workspace, not the cwd. Documented in `--help`; tests use explicit targets.
- **Partial failure mid-batch** (permissions, file vanishing): isolated per
  file, reported on stderr, exit `1`; already-removed files stay removed and
  a re-run is safe (idempotent, D7).
- **Traversal surprises:** symlink loops and giant vendor trees are neutralised
  by `followlinks=False` plus pruning (D1); permission-denied subdirectories
  surface as warnings, not crashes.
- Overall risk level: **Low–Medium**, concentrated entirely in the
  false-positive-deletion mode above and mitigated by design.
