# Plan: Temperature Conversion Module

## Problem Statement (Restated)

Create a small Python module that converts a temperature from Celsius to Fahrenheit, and provide automated tests verifying the conversion for representative inputs, including freezing point, boiling point, and a negative Celsius value.

## Explicit Requirements

1. Create a Python file named `temperature.py`.
2. `temperature.py` must export a function named `celsius_to_fahrenheit` that takes one argument, `c`.
3. `celsius_to_fahrenheit(c)` must return `c * 9/5 + 32` (Celsius value converted to Fahrenheit).
4. Create a test file named `test_temperature.py`.
5. Tests must use Python's `unittest` framework.
6. Tests must cover:
   - Input `0`
   - Input `100`
   - A negative value

## Constraints

1. This planning step must not write any implementation code yet.
2. This planning step must create only this plan file and must not touch any other file.
3. The implementation, when later authorized, is limited to the two named files: `temperature.py` and `test_temperature.py`.
4. Tests must use `unittest` (not another test framework).
5. No additional features, input validation, command-line interface, or rounding behaviour are specified in the problem statement.

## Open Questions or Ambiguities

None.

## Proposed Implementation Approach

Create `temperature.py` with a single exported function `celsius_to_fahrenheit(c)` implementing the stated arithmetic formula directly, and create `test_temperature.py` with `unittest` test cases asserting the expected Fahrenheit results for inputs `0`, `100`, and one negative Celsius value, then run the tests to verify they pass.

## Riskiest Part

None. — The arithmetic is a single linear formula with no I/O, external dependencies, edge-case handling, or ambiguity in the expected behaviour; the only failure mode is a trivial correctness/typo error, which the three specified test cases directly catch.
