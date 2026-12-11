# Software Factory Plan

## Problem Statement (Restated)

Create a small Python greeting utility and its unit tests. The utility must provide a greeting function that builds a greeting by combining a fixed prefix, a caller-supplied name, and a fixed suffix. The tests must verify this behavior for a typical name and for an empty name.

## Explicit Requirements

1. Create a Python file named `greet.py` in the repository root.
2. `greet.py` must export a function named `greet` that accepts one argument, `name`.
3. `greet(name)` must return the string `"Hello, "` followed by `name`, followed by `"!"`.
4. Create a Python file named `test_greet.py` in the repository root.
5. `test_greet.py` must use the `unittest` testing framework.
6. `test_greet.py` must cover at least:
   - A normal (non-empty) name.
   - The empty string (`""`) as the name.
7. Each test must assert the exact expected greeting string produced by `greet`.

## Constraints

1. This planning step must not write implementation code; only `SF_PLAN.md` is created now, and no other file is modified.
2. The forthcoming implementation is limited to the two named files, `greet.py` and `test_greet.py`.
3. The greeting format is fixed exactly as `"Hello, " + name + "!"`; no additional formatting, trimming, or validation is specified.
4. No third-party dependencies are required; the tests use Python's standard-library `unittest`.

## Open Questions or Ambiguities

None.

## Proposed Implementation Approach

In the implementation phase, create `greet.py` with a single exported `greet(name)` function that returns the concatenation of the fixed prefix `"Hello, "`, the `name` argument, and the fixed suffix `"!"`, and create `test_greet.py` using `unittest` with a test case for a normal name and a test case for the empty string, each asserting the exact concatenated result.

## Riskiest Part

None — the behavior is fully specified by the concatenation formula, including the empty-string case, so there is no material technical risk beyond matching the exact output format and file/function names.
