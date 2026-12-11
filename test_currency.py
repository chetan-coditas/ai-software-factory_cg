import unittest
from decimal import ROUND_HALF_EVEN, Decimal, getcontext, localcontext

from currency import format_currency


class TestFormatCurrency(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(format_currency(1234.5), "$1,234.50")

    def test_each_currency(self):
        self.assertEqual(format_currency(1234.5, "USD"), "$1,234.50")
        self.assertEqual(format_currency(1234.5, "EUR"), "\u20ac1,234.50")
        self.assertEqual(format_currency(1234.5, "GBP"), "\u00a31,234.50")
        self.assertEqual(format_currency(1234.5, "JPY"), "\u00a51,235")
        self.assertEqual(format_currency(1234.5, "INR"), "\u20b91,234.50")
        self.assertEqual(format_currency(1234.5, "CHF"), "CHF 1,234.50")

    def test_case_insensitive_currency(self):
        self.assertEqual(format_currency(1, "usd"), "$1.00")
        self.assertEqual(format_currency(1, "Eur"), "\u20ac1.00")
        self.assertEqual(format_currency(1, " usd "), "$1.00")

    def test_zero_and_trailing_zeros(self):
        self.assertEqual(format_currency(0), "$0.00")
        self.assertEqual(format_currency(5), "$5.00")
        self.assertEqual(format_currency(5.1), "$5.10")

    def test_grouping(self):
        self.assertEqual(format_currency(999), "$999.00")
        self.assertEqual(format_currency(1000), "$1,000.00")
        self.assertEqual(format_currency(1000000), "$1,000,000.00")
        self.assertEqual(format_currency(1234567.89), "$1,234,567.89")

    def test_int_and_decimal_inputs(self):
        self.assertEqual(format_currency(7), "$7.00")
        self.assertEqual(format_currency(Decimal("3.50")), "$3.50")

    def test_rounding_half_up(self):
        self.assertEqual(format_currency(2.345), "$2.35")
        self.assertEqual(format_currency(Decimal("1.005")), "$1.01")
        self.assertEqual(format_currency(Decimal("1.004")), "$1.00")
        self.assertEqual(format_currency(1234.5, "JPY"), "\u00a51,235")
        self.assertEqual(format_currency(1234.4, "JPY"), "\u00a51,234")
        # Rounding carries into a new thousands group.
        self.assertEqual(format_currency(Decimal("999.995")), "$1,000.00")
        self.assertEqual(format_currency(Decimal("999.5"), "JPY"), "\u00a51,000")

    def test_float_converted_via_str(self):
        self.assertEqual(format_currency(0.1 + 0.2), "$0.30")
        # 2.345 as a float is 2.345000000000000195..., so str() conversion
        # plus half-up must still give $2.35, not $2.34.
        self.assertEqual(format_currency(2.345), "$2.35")

    def test_negative_and_negative_zero(self):
        self.assertEqual(format_currency(-1234.5), "-$1,234.50")
        self.assertEqual(format_currency(-0.001), "$0.00")
        self.assertEqual(format_currency(Decimal("-0.00")), "$0.00")
        # Half-up ties round away from zero for negative amounts too.
        self.assertEqual(format_currency(Decimal("-1.005")), "-$1.01")
        self.assertEqual(format_currency(Decimal("-1.004")), "-$1.00")

    def test_jpy_no_minor_units(self):
        self.assertEqual(format_currency(1000, "JPY"), "\u00a51,000")
        self.assertEqual(format_currency(0, "JPY"), "\u00a50")

    def test_eur_german_locale(self):
        self.assertEqual(
            format_currency(-1234.5, "EUR", "de_DE"), "-1.234,50 \u20ac"
        )
        self.assertEqual(
            format_currency(1234.5, "EUR", "de_DE"), "1.234,50 \u20ac"
        )

    def test_other_locales(self):
        self.assertEqual(
            format_currency(1234.5, "GBP", "en_GB"), "\u00a31,234.50"
        )
        self.assertEqual(
            format_currency(1234.5, "EUR", "fr_FR"), "1 234,50 \u20ac"
        )
        self.assertEqual(
            format_currency(1234.5, "JPY", "ja_JP"), "\u00a51,235"
        )
        # Remaining supported locales (es_ES suffix, en_IN/hi_IN prefix).
        self.assertEqual(
            format_currency(1234.5, "EUR", "es_ES"), "1.234,50 \u20ac"
        )
        self.assertEqual(
            format_currency(1234.5, "INR", "en_IN"), "\u20b91,234.50"
        )
        self.assertEqual(
            format_currency(1234.5, "INR", "hi_IN"), "\u20b91,234.50"
        )
        # CHF's symbol carries a trailing space for prefix use; as a
        # suffix it must render bare, with no trailing space.
        self.assertEqual(
            format_currency(1234.5, "CHF", "de_DE"), "1.234,50 CHF"
        )

    def test_large_integer_beyond_default_precision(self):
        amount = 123456789012345678901234567890  # 30 digits > prec 28
        self.assertEqual(
            format_currency(amount),
            "$123,456,789,012,345,678,901,234,567,890.00",
        )

    def test_amount_type_errors(self):
        for bad in (True, False, "1.00", b"1.00", None, 1 + 2j, [1], {"a": 1}):
            with self.assertRaises(TypeError):
                format_currency(bad)

    def test_non_finite_amounts(self):
        for bad in (
            float("nan"),
            float("inf"),
            float("-inf"),
            Decimal("NaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
        ):
            with self.assertRaises(ValueError):
                format_currency(bad)

    def test_currency_type_errors(self):
        for bad in (None, 123, b"USD", ["USD"]):
            with self.assertRaises(TypeError):
                format_currency(1, bad)

    def test_currency_value_errors(self):
        for bad in ("", "US", "US1", "XXX", "USDD", "   "):
            with self.assertRaises(ValueError):
                format_currency(1, bad)

    def test_locale_type_errors(self):
        for bad in (None, 123, b"en_US"):
            with self.assertRaises(TypeError):
                format_currency(1, "USD", bad)

    def test_locale_value_errors(self):
        for bad in ("", "xx_YY", "en", "de", "not_a_locale", "en_US_extra",
                    "en_", "_US"):
            with self.assertRaises(ValueError):
                format_currency(1, "USD", bad)

    def test_locale_case_and_separator_normalization(self):
        self.assertEqual(
            format_currency(1234.5, "USD", "en-us"), "$1,234.50"
        )
        self.assertEqual(
            format_currency(1234.5, "USD", "EN_US"), "$1,234.50"
        )
        self.assertEqual(
            format_currency(1234.5, "USD", " en_US "), "$1,234.50"
        )

    def test_validation_order_amount_first(self):
        with self.assertRaises(TypeError):
            format_currency("1.00", "XXX", "xx_YY")

    def test_validation_order_currency_before_locale(self):
        # Currency is resolved before locale (§5.1): with both invalid,
        # the currency error must surface.
        with self.assertRaisesRegex(ValueError, "unsupported currency"):
            format_currency(1, "XXX", "xx_YY")

    def test_ignores_ambient_decimal_context(self):
        # Output must not depend on (or mutate) the caller's Decimal
        # context: half-up rounding and >28-digit precision still apply
        # under a hostile ambient context.
        with localcontext() as ctx:
            ctx.prec = 5
            ctx.rounding = ROUND_HALF_EVEN
            self.assertEqual(
                format_currency(Decimal("1234567.895")), "$1,234,567.90"
            )
            self.assertEqual(getcontext().prec, 5)
            self.assertEqual(getcontext().rounding, ROUND_HALF_EVEN)


if __name__ == "__main__":
    unittest.main()
