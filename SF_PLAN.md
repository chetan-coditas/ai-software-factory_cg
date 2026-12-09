# SF_PLAN — Calculator

## Problem Statement (restated)

Create a minimal Python calculator module that provides two basic arithmetic operations, addition and subtraction, and provide automated unit tests for those operations, including cases involving negative numbers.

## Explicit Requirements

- Create a Python file named `calculator.py`.
- `calculator.py` must export a function `add(a, b)` that returns `a + b`.
- `calculator.py` must export a function `subtract(a, b)` that returns `a - b`.
- Create a test file named `test_calculator.py`.
- `test_calculator.py` must use Python's `unittest` framework.
- Tests must cover both `add` and `subtract`.
- Tests must include negative numbers.

## Constraints

- Implementation language is Python.
- Tests must use the standard-library `unittest` framework.
- Function names and signatures are fixed: `add(a, b)` and `subtract(a, b)`.
- This architect step produces this plan only; no implementation code is written in this step.
- No additional external dependencies are required for the stated scope.

## Open Questions / Ambiguities

None.

## Proposed Implementation Approach

Create `calculator.py` containing two pure functions, `add(a, b)` returning `a + b` and `subtract(a, b)` returning `a - b`, and create `test_calculator.py` using `unittest` with test cases for both functions covering ordinary and negative-number inputs.

## Riskiest Part

None. The operations are built-in Python arithmetic with no I/O, external dependencies, or complexity, so there is no material technical risk.

APPROACH: Create `calculator.py` with pure `add(a, b)` and `subtract(a, b)` functions using Python's `+` and `-` operators, and cover both with `unittest` tests in `test_calculator.py` including negative numbers.
RISK: None.
