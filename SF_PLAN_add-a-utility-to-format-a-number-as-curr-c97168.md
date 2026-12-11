# SF_PLAN — Add a utility to format a number as currency

## 1. Problem Statement (restated)

Add a small, reusable Python utility that converts a numeric amount
(`1234.5`) into a deterministic, human-readable currency string
(`$1,234.50`), failing loudly on invalid input instead of silently
producing a misleading money string. No implementation code is written
in this architect step; this document is the design and plan only.

> **Status (implementation delivered):** `currency.py` and
> `test_currency.py` now implement this plan. The §7 error contract is
> implemented and tested, and the §11 assumptions are adopted as
> implemented: `ROUND_HALF_UP` rounding, a leading `-` for negatives
> (negative zero renders unsigned), non-finite amounts raise
> `ValueError`, non-`str` currency/locale raise `TypeError`, and
> unsupported locales raise `ValueError`.

## 2. Workspace grounding (verified by inspection)

- Flat, single-purpose modules at the repository root:
  `calculator.py:1` (`add`/`subtract`) and `temperature.py:1`
  (`celsius_to_fahrenheit`), each with a companion `unittest` module
  (`test_calculator.py:6`, `test_temperature.py:6`-style structure:
  `unittest.TestCase` class, `unittest.main()` guard).
- No existing currency/money/locale/formatting code anywhere in the
  repo (content search for `currency`/`format_currency`: no matches),
  and no dependency manifest (`pyproject.toml`, `requirements.txt`,
  `setup.py` all absent), so the design must be standard-library only.
- Runtime available in this workspace: Python 3.9.6. Code must
  therefore avoid 3.10+ syntax (no `match` statements, no
  `X | Y` runtime type unions) to stay compatible.
- Default `decimal` context is precision 28 / `ROUND_HALF_EVEN`
  (verified locally) — see §4/§6: the design must not silently inherit
  either for money rounding or for very large amounts.

## 3. Requirements trace (as provided)

- **FR-1 Location/API:** new module `currency.py` at repo root exposing
  one public function `format_currency(amount, currency="USD", locale="en_US")`
  returning `str`; pure, no side effects (no printing, file/network I/O,
  or global-state mutation); no CLI.
- **FR-2 Input types:** `int` / `float` / `decimal.Decimal` accepted;
  `bool` rejected with `TypeError` (before the `int` check, since
  `bool` subclasses `int`); floats converted via `Decimal(str(amount))`;
  all arithmetic in `Decimal`, never binary float; `str`/`bytes`/`None`/
  complex rejected with `TypeError`.
- **FR-3 Currency:** ISO 4217 code, case-insensitive, normalized to
  upper case; supported set with symbol/minor units — USD `$`/2,
  EUR `€`/2, GBP `£`/2, JPY `¥`/0, INR `₹`/2, CHF `CHF ` (code, trailing
  space)/2; unsupported/malformed code raises `ValueError`; decimal
  places come from the currency, trailing zeros always shown.
- **Goals:** correctly grouped, rounded, symbol-prefixed/suffixed
  output; byte-identical across OS/host locale; loud failure on
  invalid input.

> Note: the requirements text supplied to this step was truncated
> mid-FR-3. Locale set, negative-number placement, rounding mode, and
> non-finite handling beyond the visible text are therefore fixed as
> explicit design decisions in §5–§7 below and flagged in §11. The
> implementer must re-check them against the full requirements
> document before coding and treat any conflict found there as
> overriding the assumptions marked *(assumed)*.

## 4. Technology choices

| Concern | Choice | Rationale / rejected alternative |
|---|---|---|
| Numeric core | `decimal.Decimal` only (stdlib) | Exact decimal arithmetic; float only as input, converted via `Decimal(str(amount))` per FR-2. No `float` arithmetic anywhere after conversion. |
| Rounding | `Decimal.quantize(..., rounding=ROUND_HALF_UP)` inside an explicit `localcontext` *(assumed mode — see §11)* | Commercial half-up is the least-surprising money default and is deterministic; do **not** rely on the ambient context (`ROUND_HALF_EVEN`, prec 28), which would both change tie behaviour and raise `InvalidOperation` on >28-digit amounts. Set precision from the operand's digit count + minor units. |
| Locales | Hand-written, data-driven table in-module; **no** `locale` module | `locale.setlocale`/`locale.format_string` depend on host OS locale data and raise on missing locales — violates the cross-platform determinism goal. `babel` rejected: third-party, undeclared dependency, against the stdlib-only pattern of `calculator.py`/`temperature.py`. |
| Currencies | Hand-written table in-module (§5.1) | Requirements fix the supported set and symbols; a table keeps extension a one-line data change. No currency stays dynamic/configurable. |
| Grouping/separators | Manual string grouping of the quantized `Decimal` rendered with `format(value, "f")` | `format(value, "f")` groups nothing and never uses scientific notation — safe base. Grouping then applied by locale rule (§6). No `%`/f-string float formatting of the amount. |
| Tests | `unittest`, mirroring `test_calculator.py:6` | Consistent with every existing test module; runnable via `python -m unittest` with no new tooling. |
| Compatibility | Python 3.9-compatible stdlib only | Matches verified interpreter; no new files beyond the two in §5, no packaging changes. |

## 5. Component / file-level design

### 5.1 New file: `currency.py` (repo root) — the only implementation file

Single-module, function-per-concern internally; exactly one public name.

| Component | Kind | Responsibility |
|---|---|---|
| `_CURRENCIES` | module constant (dict) | FR-3 table: `code -> (symbol, minor_units)`, e.g. `USD -> ("$", 2)`, `JPY -> ("¥", 0)`, `CHF -> ("CHF ", 2)`. Data only, no logic. |
| `_LOCALES` | module constant (dict) | `locale -> (thousands_sep, decimal_sep, symbol_position)` where position is prefix or suffix; `en_US` = (`,`, `.`, prefix) is mandatory (the default). Any further locales (e.g. `en_GB`, `de_DE`) only as listed in the full requirements — see §11. Lookup is exact-match on the normalized tag; unknown tag → `ValueError` *(assumed)*. |
| `_to_decimal(amount)` | private helper | Type gate + conversion: reject `bool` **first** with `TypeError`; accept `int`/`Decimal` as-is (exact), `float` via `Decimal(str(amount))`; reject everything else with `TypeError`. Then reject non-finite values (`NaN`, `±Infinity`, from either float or `Decimal`) with `ValueError` *(assumed — a money string for `nan` can only mislead)*. |
| `_resolve_currency(currency)` | private helper | Require `str` (else `TypeError`); strip + upper-case; look up in `_CURRENCIES`; unknown/malformed (non-alpha, length ≠ 3, unsupported) → `ValueError` per FR-3. Returns `(code, symbol, minor_units)`. |
| `_resolve_locale(locale)` | private helper | Require `str` (else `TypeError`); exact lookup in `_LOCALES`; unknown → `ValueError` *(assumed)*. Never consults host locale. |
| `_quantize(dec, minor_units)` | private helper | `localcontext` with precision sized to the operand; quantize to `10^-minor_units` with `ROUND_HALF_UP`; normalize a zero result's sign away (`-0.00` → `0.00`). |
| `_render(quantized, locale_spec, symbol, *, negative)` | private helper | Split the `format(quantized, "f")` string into integer/fraction parts at `.`; group integer part in threes from the right with the locale thousands separator; rejoin with the locale decimal separator (omitted entirely when minor units = 0, e.g. JPY); place symbol per locale position (single space before a suffix symbol; prefix uses the symbol as stored, so CHF's trailing space is preserved); prepend `-` to the whole string for negatives: `-$1,234.50` / `-1.234,50 €` *(assumed placement)*. |
| `format_currency(amount, currency="USD", locale="en_US")` | **public API** | Orchestrator only: `_to_decimal` → finite check → `_resolve_currency` → `_resolve_locale` → `_quantize` → `_render` → return `str`. No I/O, no printing, no mutation of any global/context state (quantize under `localcontext`, never `getcontext()`). |

Validation order is fixed as above (amount type → finiteness →
currency → locale) so multi-error inputs fail deterministically;
single-error inputs are unaffected by the order.

### 5.2 New file: `test_currency.py` (repo root) — the only test file

Mirror `test_calculator.py` exactly in style: `import unittest`,
`from currency import format_currency`, one `TestCase` subclass (split
by concern if it grows: happy paths, rounding, errors), `unittest.main()`
guard. Test matrix in §8. No third-party test framework, no fixtures on
disk, no network.

### 5.3 Explicitly untouched

`calculator.py`, `temperature.py`, all existing `test_*.py`, `README.md`,
and this plan file. No packaging/dependency files are created or edited.

## 6. Algorithm (implementation sequence, per call)

1. Convert/validate `amount` via `_to_decimal` (bool-first check;
   float through `str()`; reject non-finite).
2. Resolve `currency` (upper-case, table lookup) → symbol + minor units.
3. Resolve `locale` (table lookup) → separators + symbol position.
4. Quantize in a local `Decimal` context (precision sized to input)
   with `ROUND_HALF_UP` to the currency's minor units; drop sign of zero.
5. Render with `format(quantized, "f")`: group integer part by threes,
   join fraction with locale decimal separator (none for JPY),
   attach symbol by locale position, attach leading `-` if negative.
6. Return the string. Nothing is printed, stored, or cached.

Worked expectations (acceptance examples):
`1234.5/USD/en_US -> "$1,234.50"`; `1234.5/JPY -> "¥1,235"`;
`2.345 (float) -> "$2.35"` (via `str` conversion + half-up);
`Decimal("1.005") -> "$1.01"`; `-1234.5 -> "-$1,234.50"`;
`-0.001 -> "$0.00"`; `"usd"` ≡ `"USD"`; `1000000 -> "$1,000,000.00"`.

## 7. Error-handling contract

| Input condition | Behaviour |
|---|---|
| `amount` is `bool`, `str`, `bytes`, `None`, complex, list, … | `TypeError` |
| `amount` is `nan`/`inf`/`-inf` (float or `Decimal`) | `ValueError` *(assumed)* |
| `currency` is not a `str` | `TypeError` *(assumed)* |
| `currency` malformed/unsupported (`""`, `"US"`, `"US1"`, `"XXX"`) | `ValueError` |
| `locale` is not a `str` | `TypeError` *(assumed)* |
| `locale` unsupported | `ValueError` *(assumed)* |
| Any valid input | returns `str`, never `None`, never raises |

## 8. Implementation plan (ordered steps, with verification gates)

1. **Create `currency.py` skeleton:** module docstring, `_CURRENCIES`
   (FR-3 table verbatim) and `_LOCALES` constants, public signature
   exactly as FR-1. No logic yet. *Gate: file imports cleanly on 3.9.*
2. **Input pipeline:** implement `_to_decimal` (bool-first), finiteness
   check, `_resolve_currency`, `_resolve_locale` with the §7 contract.
   *Gate: manual calls for each error row raise the specified type.*
3. **Money core:** `_quantize` (sized `localcontext`, `ROUND_HALF_UP`,
   negative-zero normalization) and `_render` (grouping, separators,
   symbol placement, sign). Wire up `format_currency` per §5.1/§6.
   *Gate: §6 worked examples all match, run under two different
   `LC_ALL` settings with identical output (determinism check).*
4. **Create `test_currency.py`** with `unittest` cases covering:
   - happy paths per currency (all six symbols incl. JPY 0-decimals
     and CHF code-prefix), defaults (`currency`/`locale` omitted);
   - grouping (0, 999, 1000, 1234567.89), trailing zeros (`5 -> $5.00`);
   - rounding ties (`2.345`, `1.005`, JPY `1234.5 -> ¥1,235`) and
     float-via-`str` cases (`0.1 + 0.2`-style input);
   - negatives, negative zero, zero;
   - `Decimal` and `int` inputs, very large integer (>28 digits);
   - case-insensitive currency (`"usd"`, `"Eur"`);
   - every `TypeError`/`ValueError` row of §7 (`assertRaises`).
   *Gate: `python3 -m unittest test_currency -v` — all pass.*
5. **Regression + hygiene:** `python3 -m unittest discover -v` (all
   pre-existing suites still pass), `python3 -m py_compile currency.py
   test_currency.py`, and confirm `git status` shows only the two new
   files added. *Gate: clean except `currency.py` + `test_currency.py`.*

## 9. Constraints

- Standard library only; no new dependencies or manifest changes
  (none exist in the repo today).
- Python 3.9.6-compatible; flat repo-root modules, `unittest` style
  matching `test_calculator.py:1`.
- Pure function: no I/O, printing, CLI, environment reads
  (`LC_*`/`LANG` must not influence output), or mutation of the
  caller's `Decimal` context or any module-global state.
- Implementation stage touches exactly two new files (§5.1, §5.2);
  this architect stage touches only this plan file.
- Determinism: identical output for identical inputs on every OS,
  interpreter patch level, and host locale configuration.

## 10. Non-goals

Parsing currency strings back to numbers, exchange-rate conversion,
accounting-style parentheses for negatives (unless the full
requirements specify it), per-country digit-grouping schemes beyond
thousands-by-threes (e.g. Indian lakh grouping for INR — the amount
digits are grouped uniformly per locale; see §11), and any `Decimal`
subclass/`Money` value type.

## 11. Assumptions and open questions (from the truncated requirements)

1. **Locale set beyond `en_US`:** unknown from the visible text. Plan
   assumes a small fixed table, at minimum `en_US`, with unsupported
   locales raising `ValueError`. *Confirm the full list (and each
   locale's separators/symbol position) before step 1 of §8.*
2. **Rounding mode:** `ROUND_HALF_UP` assumed (commercial norm);
   `ROUND_HALF_EVEN` would change tie cases (`1.005 -> $1.00`).
   *Confirm; this is a one-constant change in `_quantize`.*
3. **Negative presentation & negative zero:** leading `-` outside the
   symbol, and `-0.00` rendered as `$0.00`, both assumed.
4. **Non-string `currency`/`locale` → `TypeError`; non-finite amount →
   `ValueError`:** assumed extensions of FR-2/FR-3's "fail loudly".
5. **INR grouping:** assumed plain thousands grouping (locale-driven),
   not Indian-system grouping; the currency table carries no grouping
   rule, so this follows from the locale-only grouping design.

## 12. Riskiest part

Locale behaviour is the risk: the requirements text available here is
truncated before the locale rules, so symbol placement, separators,
the supported locale set, and unsupported-locale handling are partly
assumed — and money formatting is exactly where a wrong separator or
rounding tie (half-up vs half-even) silently corrupts displayed
amounts while every happy-path test still passes. Mitigation is
baked into the plan: table-driven locales (single-point correction),
explicit `localcontext` half-up quantization, host-locale independence,
and a §8 test matrix pinning grouping/rounding/symbol cases per
currency before any code is accepted.

APPROACH: Add a stdlib-only `currency.py` at the repo root exposing one pure `format_currency(amount, currency="USD", locale="en_US")` that converts input via `Decimal(str(...))` for floats, quantizes with explicit half-up rounding to the currency's minor units, and renders with table-driven currency/locale data (never the host locale), plus a matching `unittest` module `test_currency.py`.
RISK: The requirements text was truncated before the locale rules, so supported locales, symbol placement, separators, and the rounding tie mode are partly assumed — a wrong assumption silently mis-display money amounts despite passing happy-path tests.
