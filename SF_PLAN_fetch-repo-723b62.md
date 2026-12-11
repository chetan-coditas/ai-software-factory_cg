# Technical Design — Fetch Repo

## 1. Summary

Deliver one new, standard-library-only Python utility, `fetch_repo.py`, at the
repository root. It obtains one Git repository per invocation: it **clones**
when the destination does not exist (or exists as an empty directory), and it
**fetches** into an existing local clone when the destination is already a Git
repository — updating fetched references only, never the working tree. The
repository URL (`https://`, `ssh://`, scp-like SSH, `file://`, or a local path)
and an optional branch are passed through to the `git` executable; nothing is
hardcoded and no hosting-provider API, credentials, pulling, or checkout are
involved. The same logic is exposed programmatically (`fetch_repo(...)`
returning the destination `pathlib.Path`) and via the command line
(main()/script execution).

This document is the Architect-stage output only. No implementation code is
written in this stage; only this plan file is created.

## 2. Verified Current State (grounding)

- Repository root contains small stdlib-only utilities with paired `unittest`
  files: `temperature.py`/`test_temperature.py`, `calculator.py`/
  `test_calculator.py`, `currency.py`/`test_currency.py`,
  `remove_empty_text_files.py`/`test_remove_empty_text_files.py`; no
  `fetch_repo.py` exists yet. No package layout, `pyproject.toml`, or
  third-party dependencies exist — the deliverable must match this
  single-module-at-root pattern.
- Branch is `sf/fetch-repo-723b62`; origin is
  `https://github.com/chetan-coditas/ai-software-factory_cg.git` (https). The
  URL is an input per the requirements; this origin is never hardcoded.
- Interpreter/environment verified on this machine: Python 3.9.6, Git 2.50.1
  (Apple Git). Implementation must avoid 3.10+-only syntax (bare `X | Y`
  annotations, `match`).
- Behaviour verified experimentally against throwaway local repositories
  (no network):
  - `git clone --branch <b> -- <url> <dest>` works, checks out `<b>`, and
    clones happily into a pre-existing *empty* directory.
  - `git fetch <url>` with no refspec updates only `FETCH_HEAD` — it does
    **not** update `origin/*`. An explicit refspec such as
    `+refs/heads/*:refs/remotes/fetch-repo/*` updates that remote-tracking
    namespace (and `FETCH_HEAD`) while leaving the working tree and all
    configured remotes untouched.
  - A URL beginning with `-` (e.g. `--upload-pack=<cmd>`) is parsed by
    `git clone` as an *option* and causes Git to attempt to execute the named
    command — argument injection is a real hazard, not theoretical (§4.3 D1).

## 3. Requirements Trace

| Requirement | Design component (see §4) |
|---|---|
| FR-1 Programmatic interface: `fetch_repo.py`, public `fetch_repo(url, destination=None, branch=None)`, returns destination on success | §4.2 public function contract |
| FR-2 Clone when destination does not exist | `_clone()` — `git clone [--branch b] -- <url> <dest>` |
| FR-3 Fetch (no working-tree change) when destination is an existing Git repo | `_fetch()` — `git -C <dest> fetch --no-tags <url> <refspec>` into `refs/remotes/fetch-repo/*` |
| FR-4 Optional branch | `--branch` on clone; branch-scoped refspec on fetch |
| FR-5 URL pass-through: HTTPS, SSH, `file://`, local path | Validated string passed verbatim as one argv element; schemes never parsed beyond destination-name derivation |
| FR-6 Clear errors: invalid input, missing Git, unsafe destination, failed Git operation | §4.3 D1–D2 validation/error taxonomy; CLI exit codes (§4.2) |
| FR-7 Command-line interface | `main(argv=None)` + `argparse` (`url`, optional `destination`, `--branch/-b`) |
| FR-8 Offline-capable automated tests | §6 step 5: integration tests on local temp repos + mocked-`subprocess` unit tests |

Out of scope, per requirements (pull/merge/checkout into an existing tree,
deleting/overwriting destinations, provider APIs, archives, credential
handling, submodules/LFS, multi-repo fetching, GUI/service) — see §7.

## 4. Component / File-Level Approach

### 4.1 Files

| File | Action in implementation stage | Purpose |
|---|---|---|
| `fetch_repo.py` | **Create** (only deliverable) | CLI + importable fetch/clone utility |
| `test_fetch_repo.py` | **Create** (tests) | `unittest` coverage: local-repo integration tests + mocked-subprocess unit tests; never touches the real workspace or the network |
| All existing files (incl. this plan) | Untouched | No renames, edits, or deletions |

No new directories, dependencies, configuration files, or entry points.

### 4.2 Module structure — `fetch_repo.py`

Single module, stdlib only (`argparse`, `os`, `shutil`, `subprocess`, `sys`,
`pathlib.Path`, `urllib.parse`, `typing`). Responsibilities:

| Component | Responsibility | Contract |
|---|---|---|
| Constants | Fetch namespace `FETCH_REMOTE_NAMESPACE = "fetch-repo"` | Module-level, documented |
| `fetch_repo(url, destination=None, branch=None) -> Path` | Public entry point (FR-1): validate → locate Git → resolve destination → clone or fetch → return destination | Returns the destination `Path` (as resolved) on success; raises `ValueError` for invalid input/unsafe destination, `RuntimeError` for missing Git or a failed Git operation (§4.3 D2) |
| `_clean_url(url) -> str` / `_clean_branch(branch)` | Input validation/normalisation (D1) | `ValueError` on any rule violation, raised **before** any subprocess runs |
| `_derive_destination(url) -> Path` | Default destination name from URL (D3) | `ValueError` if no usable name can be derived |
| `_is_git_repository(dest) -> bool` | Existing-clone detection | `(dest / ".git").exists()` — covers normal clones (dir) and worktrees/submodules (`.git` file) |
| `_ensure_git() -> str` | Locate the executable | `shutil.which("git")`; `RuntimeError` if absent |
| `_run_git(command) -> None` | Single subprocess choke-point | List-form argv, `shell=False`, captured output; non-zero exit → `RuntimeError` carrying Git's stderr; `OSError` → `RuntimeError` |
| `_clone(...)` / `_fetch(...)` | The two operations (D4/D5) | Return an action label (`"cloned"`/`"fetched"`) for CLI reporting without re-probing the filesystem |
| `main(argv=None) -> int` | CLI adapter: `argparse`, reporting, exit codes | `0` success; `2` invalid input/unsafe destination; `1` missing Git or failed Git operation |
| `if __name__ == "__main__":` guard | `raise SystemExit(main())` | Script execution (FR-7) |

Public signature lock: parameter names are exactly `url`, `destination`,
`branch`. `destination` accepts `str` or `os.PathLike` (converted via
`Path(...)`); `url` accepts `str` (a `PathLike` local path is accepted via
`os.fspath` and treated as its string form; `bytes` is rejected). An explicit
empty-string `branch` is an error, **not** equivalent to `None`.

### 4.3 Core algorithms and locked decisions

**D1 — Validation before any subprocess (option-injection defence).**
Because the URL and branch become Git argv elements, validation is a security
control, not cosmetics (§2: a leading-dash URL is executed as a Git option):

- URL: must be a non-empty string after stripping surrounding whitespace; must
  not begin with `-`; must contain no whitespace or control characters
  anywhere. No scheme allow-list — HTTPS, SSH (incl. scp-like `git@host:path`),
  `file://`, and plain local paths are all passed through verbatim.
- Branch (when given): must be non-empty, must not begin with `-`, and must
  contain no whitespace/control characters and none of `~ ^ : ? * [ \`, no
  `..` substring, and must not end with `/` or `.lock`. (Deliberately a small,
  conservative subset of `git check-ref-format` rules — no extra subprocess.)
- The clone command additionally places `--` before the URL, so even a
  hypothetical validation miss cannot turn the URL into an option there.
  All invocations are argv lists with `shell=False`; no shell string is ever
  built from user input.

**D2 — Error taxonomy (FR-6).**
`ValueError` = caller/input problems detectable before Git runs (invalid URL
or branch, destination is a file, destination is a non-empty non-Git
directory, underivable destination name). `RuntimeError` = environment/Git
problems (no `git` on `PATH`; Git exits non-zero — message includes the
command's stderr, stripped; `OSError` from spawning). No custom exception
types in v1 — matches the codebase's simplicity and keeps `except` clauses in
callers trivial. CLI maps these to exit codes `2`/`1` respectively (§4.2);
argparse's own usage errors also exit `2` (standard `argparse` behaviour,
accepted as-is).

**D3 — Destination resolution.**
Explicit destination wins; it is converted to `Path` and resolved
(`Path.resolve()`, so `.`/`..`/symlinks are normalised before any probe).
When omitted, the name is derived from the URL: take the URL with trailing
`/` stripped; for scheme URLs (`://` present) use the last segment of the
parsed path; otherwise use the segment after the last `/`, or after the last
`:` for scp-like syntax; strip a trailing `.git`; the result must be
non-empty and not `.`/`..` (else `ValueError` demanding an explicit
destination). Derived destination = `Path.cwd() / <name>`. For the clone path
only, missing parent directories of the destination are created
(`dest.parent.mkdir(parents=True, exist_ok=True)`) — Git does not create
leading parents itself.

**D4 — Clone path (destination absent or an existing empty directory).**
Command: `git clone [--branch <branch>] -- <url> <dest>` (branch clause
present only when a branch was given). Cloning into an existing empty
directory is verified Git behaviour (§2) and is explicitly allowed; the
destination is never cleared or removed by us. On success the clone's
default `origin` remote and checkout (default branch, or `--branch`) come
from Git itself.

**D5 — Fetch path (destination exists and `_is_git_repository` is true).**
Command: `git -C <dest> fetch --no-tags <url> <refspec>`, where the refspec
is `+refs/heads/*:refs/remotes/fetch-repo/*` with no branch, or
`+refs/heads/<branch>:refs/remotes/fetch-repo/<branch>` with one. Locked
consequences, all deliberate:

- Only remote-tracking refs under `refs/remotes/fetch-repo/` and
  `FETCH_HEAD` are updated; the working tree, index, HEAD, local branches,
  and the repository configuration are never touched (no pull/checkout/
  reset — out of scope). The leading `+` permits the fetch-repo refs to
  advance non-fast-forward, mirroring normal remote-tracking updates.
- `origin/*` is intentionally **not** updated when fetching by explicit
  URL: plain `git fetch <url>` updates only `FETCH_HEAD` (§2), and forcing
  an arbitrary URL's refs onto `origin/*` would silently corrupt a clone
  whose `origin` is a different repository (e.g. fetching a fork). The
  dedicated namespace makes the fetched state discoverable
  (`git branch -a` shows `fetch-repo/<branch>`) without side effects.
- `--no-tags` keeps tag state untouched, matching "fetch references, change
  nothing else". No remote is added/modified in the destination's config.

**D6 — Unsafe destinations are refused, never repaired.**
Destination exists and is a file/symlink-to-file → `ValueError`. Destination
exists, is non-empty, and is not a Git repository root → `ValueError`
(nothing is deleted, moved, or overwritten — FR-6 "unsafe destination").
Bare repositories (no `.git` entry at the root) fall in this bucket in v1 —
an accepted, documented limitation (§7), not an oversight.

**D7 — Subprocess execution.**
One helper, `_run_git`, runs every Git invocation: argv list, `shell=False`,
`capture_output=True`, `text=True`, inherited environment unchanged (so the
user's credential helpers, `ssh-agent`, `GIT_SSH`, etc. keep working — auth
is Git's job, not ours), no timeout in v1. Success is silent at the API
level; `main()` prints one line to stdout (`Cloned into <dest>` /
`Fetched into <dest>`, using the action label from D4/D5). Git's stderr is
surfaced only inside the `RuntimeError` message / CLI stderr on failure —
the URL itself is never echoed by us (a URL may embed credentials; see §8).

**D8 — Idempotency.**
Repeating a clone into the now-existing clone becomes a fetch (D5) — a safe,
successful no-op-or-update rather than an overwrite error. Repeating a fetch
is likewise safe. The only hard refusals are D6's.

### 4.4 Execution flow

```mermaid
flowchart TD
    A[Validate url and branch] -->|invalid| B[ValueError, CLI exit 2]
    A -->|ok| C[Locate git via shutil.which]
    C -->|missing| D[RuntimeError, CLI exit 1]
    C -->|found| E[Resolve or derive destination]
    E --> F{Destination state}
    F -->|exists: file, or non-empty non-Git| B
    F -->|absent or empty dir| G[git clone --branch? -- url dest]
    F -->|Git repository root| H[git -C dest fetch --no-tags url refspec]
    G -->|non-zero| I[RuntimeError with git stderr, CLI exit 1]
    H -->|non-zero| I
    G -->|ok| J[Return dest Path; CLI prints Cloned, exit 0]
    H -->|ok| K[Return dest Path; CLI prints Fetched, exit 0]
```

Text fallback: validate URL/branch → find `git` → resolve/derive destination
→ refuse files and non-empty non-Git directories → clone if absent/empty,
fetch (refspec into `fetch-repo/*`, working tree untouched) if a repo →
return the destination; Git failures raise with Git's stderr.

## 5. Technology Choices

- **Python standard library only** (`argparse`, `os`, `shutil`, `subprocess`,
  `pathlib`, `urllib.parse`): matches every existing module in this repo,
  zero new dependencies. The only external runtime prerequisite is the `git`
  executable on `PATH` — detected at runtime, never assumed.
- **Thin wrapper over the `git` CLI** (`subprocess` argv lists) rather than a
  Git library (e.g. GitPython/pygit2): no dependency to install, and Git
  itself handles every transport (HTTPS, SSH, `file://`, local paths),
  credential helpers, and auth prompting exactly as the user already has them
  configured. This is also what makes the offline tests possible with plain
  local paths.
- **`shutil.which("git")`** for executable discovery: portable, stdlib, and
  gives the required "missing Git" error before any destination is touched.
- **Explicit refspec fetch** (D5) instead of bare `git fetch <url>`: verified
  in §2 that the bare form updates only `FETCH_HEAD`; the refspec form
  additionally maintains discoverable remote-tracking refs without mutating
  the user's `origin` or config.
- **`unittest` + `tempfile.TemporaryDirectory` + `unittest.mock.patch` of
  `subprocess.run`** for tests, consistent with the existing suite; local
  fixture repositories exercise the real Git binary, mocks pin the exact
  argv contracts without needing a repository.
- **Compatibility floor: Python 3.9** (verified here; Git ≥ 2.28 assumed for
  test fixtures using `git init -b`). Use `typing.Optional` or equivalent;
  no 3.10+-only syntax.

## 6. Implementation Plan

1. **Preconditions** — Confirm `fetch_repo.py`/`test_fetch_repo.py` do not yet
   exist; record the current `git status`; run the existing suites
   (`python3 -m unittest discover`) green before adding anything.
2. **Scaffold `fetch_repo.py`** — Imports, `FETCH_REMOTE_NAMESPACE` constant,
   `_clean_url`/`_clean_branch` (D1), `_ensure_git`, `_run_git` (D7),
   `_derive_destination` (D3), `_is_git_repository` (D6 probe).
3. **Operations (FR-1–FR-5)** — `_clone` (D4) and `_fetch` (D5) with the exact
   argv forms locked above; public `fetch_repo(...)` orchestrating
   validation → Git lookup → destination resolution/state classification
   (absent / empty dir / repo / refused) → operation → return `Path`.
4. **CLI (FR-7)** — `argparse` with positional `url`, optional positional
   `destination`, `--branch`/`-b`; `main(argv=None) -> int` printing the
   D7 success line to stdout and errors to stderr with exit codes `0/1/2`;
   `__main__` guard.
5. **Tests — `test_fetch_repo.py`** (temp fixtures only; no network, no real
   workspace paths; fixture repos get local `user.name`/`user.email` config):
   - *Integration, clone:* local source repo → `fetch_repo(src, dest)` returns
     dest, `dest/.git` exists, tracked file contents match, HEAD matches
     source HEAD. Clone with `branch=` checks out that branch (assert
     `git branch --show-current` and a branch-only file). Clone into a
     pre-existing empty directory succeeds. Default destination: with cwd in
     a temp dir, `fetch_repo(src_url)` creates `./<derived-name>`.
   - *Integration, fetch:* clone manually with Git, add a commit to the
     source, `fetch_repo(src_url, dest)` → working-tree file content
     unchanged, `FETCH_HEAD` and `refs/remotes/fetch-repo/main` equal the new
     source HEAD, `origin/main` unchanged (locks D5). Fetch with `branch=`
     updates `refs/remotes/fetch-repo/<branch>` and does not check anything
     out.
   - *Unit (mocked `subprocess.run`/`shutil.which`):* exact clone argv
     (incl. `--` separator, `--branch` only when given) and exact fetch argv
     (incl. refspec, `--no-tags`, `-C`); missing Git → `RuntimeError` with
     zero `subprocess.run` calls; each D1 violation (empty/leading-dash/
     whitespace URL; leading-dash/`..`/whitespace/containing-`~^:?*[\\`
     branch; empty-string branch) → `ValueError` with zero Git calls;
     destination-is-file and non-empty-non-Git destination → `ValueError`
     with zero Git calls; Git exit ≠ 0 → `RuntimeError` containing the
     mocked stderr text.
   - *CLI:* `main([src, dest])` against a local repo returns `0` and prints
     the destination; `--branch` variant works; invalid URL → `2`; failing
     Git (nonexistent local source path) → `1`; one subprocess smoke test
     running the script file itself with `sys.executable`.
   - *Safety/idempotency:* second call with the same destination succeeds as
     a fetch and alters no working-tree file; pre-existing unrelated files
     in a refused destination are byte-for-byte intact after the error.
6. **Verification** — `python3 -m py_compile fetch_repo.py test_fetch_repo.py`;
   `python3 -m unittest discover` (all suites, incl. pre-existing, green);
   manual smoke against a throwaway local repo in a temp dir (clone, advance
   source, fetch, confirm working tree unchanged); `git status --short`
   shows only the two new files untracked and no tracked-file modifications.
7. **Rollback** — Trivial: delete `fetch_repo.py` and `test_fetch_repo.py`
   (nothing tracked was modified). A clone created by the utility is an
   ordinary directory the user can delete; a fetch only advanced
   `fetch-repo/*` refs and `FETCH_HEAD`, leaving prior refs recoverable via
   Git's reflog for `FETCH_HEAD` and the untouched `origin/*`.

## 7. Constraints

- **Exactly one new deliverable module** at the repository root,
  stdlib-only, Python ≥ 3.9, requiring a `git` executable on `PATH` at
  runtime (the only external prerequisite; its absence is a clean,
  early `RuntimeError`, FR-6).
- **One repository per invocation.** No pull/merge/rebase/reset/checkout/
  stash in an existing destination — fetch updates refs only (D5). No
  deleting, overwriting, or clearing of any destination, ever (D6);
  cloning into an existing *empty* directory is the sole reuse case.
- **Fetched refs live in `refs/remotes/fetch-repo/*`** (+ `FETCH_HEAD`);
  `origin/*`, local branches, tags (`--no-tags`), HEAD, index, working tree,
  and repository config are never modified by a fetch. Callers expecting
  `origin/*` to advance after a URL fetch will not see that (D5) — this is
  the locked v1 semantics, documented in the module docstring.
- **Locked contracts** (not implementer discretion): public signature and
  return type (§4.2); error taxonomy `ValueError`/`RuntimeError` (D2); CLI
  exit codes `0/1/2` and success-line format (D7); destination-name
  derivation (D3); parent-directory creation on clone (D3); input validation
  rules (D1).
- **Out of scope for v1:** credential/token/key handling and auth prompting
  (delegated entirely to the user's Git configuration); bare-repository
  destinations (refused as non-empty non-Git, D6); submodules and Git LFS
  beyond Git defaults; archive downloads; provider APIs; timeouts/
  cancellation and progress reporting; multiple repositories; GUI/service.
- **All existing files must not change**; the utility only ever writes
  inside the user-specified (or derived) destination and, for clones, its
  missing parent directories.

## 8. Risks

- **Riskiest part — argument injection into Git.** A URL or branch beginning
  with `-` is parsed by Git as options; verified locally that
  `--upload-pack=<cmd>` makes `git clone` attempt to execute `<cmd>` (§2).
  Mitigations are layered and locked: D1 rejects leading-dash (and otherwise
  malformed) URL/branch values before any subprocess runs, clone puts `--`
  before the URL, and every invocation is an argv list with `shell=False` —
  none of which depends on the caller being careful. Residual risk is a
  validation gap for some future Git option spelling; the conservative
  character rules in D1 (no whitespace/control anywhere) keep the surface
  small.
- **Fetch-semantics surprise.** Callers used to `git fetch origin` may expect
  `origin/<branch>` to advance; by design (D5) a URL fetch advances
  `fetch-repo/*` and `FETCH_HEAD` instead, leaving `origin/*` stale. This is
  safe (no silent corruption of a differently-sourced clone) but must be
  documented in the module docstring and is asserted by the §6 tests so the
  behaviour cannot drift accidentally.
- **Credentials embedded in URLs.** An `https://user:token@host/...` URL is
  passed to Git verbatim (required for it to work) and could appear in Git's
  own stderr, which we propagate in the `RuntimeError`. We never print the
  URL ourselves (D7); callers must treat raised error text as potentially
  sensitive, exactly as with running Git directly.
- **Interactive prompts / hangs.** With captured output and no timeout (D7),
  a remote demanding credentials in a non-interactive context can block or
  fail undiagnosed. Accepted for v1 (auth is out of scope): HTTPS failures
  surface as `RuntimeError` with Git's stderr; a hung prompt is preferable
  to a wrong silent failure, and Ctrl-C remains available at the CLI.
- **Wrong-destination mistakes.** Derived destinations land in the caller's
  cwd (D3), and an existing repo passed as destination receives fetched refs
  (only the namespace in D5). The refuse-don't-repair rule (D6) bounds the
  blast radius to ref updates under `fetch-repo/*`.
- Overall risk level: **Low–Medium**, concentrated in the injection and
  fetch-semantics items above, both mitigated or explicitly locked by design.
