# Technical Design — Add Test Files `a.txt` and `b.txt`

## 1. Context (verified)

- Repository root: `/Users/coditas/Documents/DEV workspace/ai-software-factory_cg`
- Existing root contents relevant to this work: `calculator.py`, `temperature.py`,
  `test_calculator.py`, `test_temperature.py`, `README.md`, `SF_PLAN.md`,
  `SF_PLAN_create-a-python-file-temperature-py-expo-73386b.md`, `.gitignore` (ignores `.DS_Store`).
- Verified absent: neither `a.txt` nor `b.txt` exists in the repository root.
- Working tree is clean (`git status` empty) at design time.
- No subdirectory convention for text fixtures exists; executable tests are
  `test_*.py` at the root. The requested `.txt` files are plain-text artifacts,
  not executable test code, and must not replace or rename the Python tests.

This document is the Architect stage output. No implementation is performed here;
`a.txt` and `b.txt` are not created by this stage.

## 2. Component / File-Level Approach

No components, modules, classes, or code changes are introduced. The design is
file-system-only: two new regular files at the repository root.

| File | Location | Type | Purpose |
|------|----------|------|---------|
| `a.txt` | Repository root (`<root>/a.txt`) | Regular file, UTF-8 plain text, non-empty | Placeholder/test artifact identified as test file a |
| `b.txt` | Repository root (`<root>/b.txt`) | Regular file, UTF-8 plain text, non-empty | Placeholder/test artifact identified as test file b |
| `SF_PLAN_add-two-test-file-in-this-codebase-with--8e05be.md` | Repository root | This design document | Architect output only; not part of the feature's end state |

Explicitly untouched: `calculator.py`, `temperature.py`, `test_calculator.py`,
`test_temperature.py`, `README.md`, `.gitignore`, and all other existing files —
no modifications, renames, or deletions (FR-4). No new directories, code,
dependencies, or unrelated files (FR-5). Filenames are case-sensitive and exact:
`a.txt`, `b.txt` (FR-1, FR-2).

Content specification (per BA assumptions, exact wording not critical provided
non-empty readable text):
- `a.txt`: a short line stating it is test file a (e.g. `Test file a`).
- `b.txt`: a short line stating it is test file b (e.g. `Test file b`).
- UTF-8 encoding, trailing newline optional but preferred for POSIX friendliness.

## 3. Technology Choices

None required. Deliberately minimal:

- **Format:** plain UTF-8 text files — no markup, no executable code.
- **Tooling:** standard filesystem creation (editor/`touch`/`printf` equivalent
  in the implementation stage) and `git` for verification. No libraries,
  packages, build steps, frameworks, or configuration changes.
- **Rationale:** any richer choice (fixtures directory, generated content,
  test harness integration) would violate FR-5/out-of-scope and add risk
  without benefit.

## 4. Implementation Plan

1. **Preconditions**
   - Confirm repository root as above.
   - Confirm `a.txt` and `b.txt` still do not exist; if either exists, stop and
     reconcile rather than overwrite (protects FR-4).
   - Confirm clean/known `git status` baseline so the final diff is attributable.
2. **Create files**
   - Create `<root>/a.txt` containing one short UTF-8 line identifying it as test file a.
   - Create `<root>/b.txt` containing one short UTF-8 line identifying it as test file b.
   - Create no directories and no other files; modify nothing existing.
3. **Verify (acceptance criteria)**
   - AC1/AC2/AC5: `ls -l a.txt b.txt` shows regular files with exact case-sensitive names at root.
   - AC3: both files are non-empty (`test -s`) and readable plain text (`cat`/`file`).
   - AC4: `git status --short` shows only untracked additions `a.txt` and `b.txt`
     (this plan file aside, per pipeline sequencing) and no ` M`/` D` entries for tracked files.
   - Regression sanity: existing tests remain collectible/runnable unchanged
     (no causal impact expected, since no code is touched).
4. **Rollback**
   - Trivial and non-destructive: delete the two new untracked files
     (`rm a.txt b.txt`). No tracked file can be affected, so no restore step exists.

## 5. Constraints

- Exact names and location: repository root only; no subdirectories (FR-1, FR-2, FR-5).
- Non-empty, readable, UTF-8 plain text in each file (FR-3).
- Zero modification/rename/deletion of any existing file (FR-4).
- No code, dependencies, executable logic in the `.txt` files, or unrelated files (FR-5).
- Content wording is unspecified by the original request; the BA's assumed
  one-line-per-file content is accepted as the contract and is reversible.
- `.gitignore` currently ignores only `.DS_Store`, so `a.txt`/`b.txt` will
  appear as untracked additions — desired for AC4 verification; no ignore-rule
  change is permitted (that would itself violate FR-4/FR-5).

## 6. Risks

- **Riskiest part:** the unspecified file content and location. Location is
  resolved by verified workspace layout (root, no fixture convention); content
  is resolved by explicit BA assumption (short identifying line, non-empty
  UTF-8). Residual risk is only that a stakeholder later wants specific
  content — mitigated because the change is two tiny untracked text files,
  editable/deletable without touching any existing code.
- No technical risk to existing Python modules/tests: the change adds no code
  and modifies nothing tracked.
- Minor operational risk: accidentally overwriting a pre-existing `a.txt`/`b.txt`
  if one appears between design and implementation — mitigated by the
  precondition existence check in §4.1.
- Overall risk level: **Low**.
