"""Format a numeric amount as a deterministic currency string.

Standard library only. Output never depends on the host OS locale:
currency symbols/minor units and locale separators come from the
in-module tables below.
"""

from decimal import Decimal, ROUND_HALF_UP, localcontext

# ISO 4217 code -> (symbol, minor units). CHF uses the code itself,
# with a trailing space so the prefix renders as "CHF 1,234.50".
_CURRENCIES = {
    "USD": ("$", 2),
    "EUR": ("\u20ac", 2),
    "GBP": ("\u00a3", 2),
    "JPY": ("\u00a5", 0),
    "INR": ("\u20b9", 2),
    "CHF": ("CHF ", 2),
}

# Locale tag -> (thousands separator, decimal separator, symbol position).
_LOCALES = {
    "en_US": (",", ".", "prefix"),
    "en_GB": (",", ".", "prefix"),
    "en_IN": (",", ".", "prefix"),
    "hi_IN": (",", ".", "prefix"),
    "de_DE": (".", ",", "suffix"),
    "fr_FR": (" ", ",", "suffix"),
    "es_ES": (".", ",", "suffix"),
    "ja_JP": (",", ".", "prefix"),
}


def _to_decimal(amount):
    """Validate the amount type and convert it to a finite Decimal."""
    # bool must be rejected before the int check (bool subclasses int).
    if isinstance(amount, bool):
        raise TypeError("amount must be int, float, or Decimal, not bool")
    if isinstance(amount, Decimal):
        value = amount
    elif isinstance(amount, int):
        value = Decimal(amount)
    elif isinstance(amount, float):
        value = Decimal(str(amount))
    else:
        raise TypeError(
            "amount must be int, float, or Decimal, not %s"
            % type(amount).__name__
        )
    if not value.is_finite():
        raise ValueError("amount must be finite, not %s" % value)
    return value


def _resolve_currency(currency):
    """Return (code, symbol, minor_units) for a supported ISO code."""
    if not isinstance(currency, str):
        raise TypeError(
            "currency must be a str, not %s" % type(currency).__name__
        )
    code = currency.strip().upper()
    if len(code) != 3 or not code.isalpha() or code not in _CURRENCIES:
        raise ValueError("unsupported currency code: %r" % currency)
    symbol, minor_units = _CURRENCIES[code]
    return code, symbol, minor_units


def _resolve_locale(locale):
    """Return (thousands_sep, decimal_sep, symbol_position) for a locale."""
    if not isinstance(locale, str):
        raise TypeError(
            "locale must be a str, not %s" % type(locale).__name__
        )
    tag = locale.strip().replace("-", "_")
    parts = tag.split("_")
    if len(parts) == 2 and parts[0] and parts[1]:
        normalized = parts[0].lower() + "_" + parts[1].upper()
    elif len(parts) == 1 and parts[0]:
        normalized = parts[0].lower()
    else:
        normalized = tag
    if normalized not in _LOCALES:
        raise ValueError("unsupported locale: %r" % locale)
    return _LOCALES[normalized]


def _quantize(value, minor_units):
    """Round half-up to the currency's minor units, dropping -0."""
    exponent = Decimal(1).scaleb(-minor_units)
    digits = value.as_tuple()
    # Size the local context to the operand so amounts with more
    # digits than the default precision (28) quantize instead of
    # raising InvalidOperation.
    prec = max(28, len(digits.digits) + minor_units + abs(digits.exponent) + 5)
    with localcontext() as ctx:
        ctx.prec = prec
        quantized = value.quantize(
            exponent, rounding=ROUND_HALF_UP, context=ctx
        )
    if quantized == 0:
        quantized = quantized.copy_abs()
    return quantized


def _group_thousands(int_part, separator):
    if not separator or len(int_part) <= 3:
        return int_part
    groups = []
    while int_part:
        groups.append(int_part[-3:])
        int_part = int_part[:-3]
    groups.reverse()
    return separator.join(groups)


def _render(quantized, locale_spec, symbol, negative):
    """Render a non-negative quantized Decimal with locale separators."""
    thousands_sep, decimal_sep, symbol_position = locale_spec
    text = format(quantized, "f")
    if "." in text:
        int_part, frac_part = text.split(".", 1)
    else:
        int_part, frac_part = text, ""
    number = _group_thousands(int_part, thousands_sep)
    if frac_part:
        number = number + decimal_sep + frac_part
    if symbol_position == "suffix":
        result = number + " " + symbol.strip()
    else:
        result = symbol + number
    if negative:
        result = "-" + result
    return result


def format_currency(amount, currency="USD", locale="en_US"):
    """Format *amount* as a currency string.

    Accepts int, float (converted via ``Decimal(str(amount))``), or
    Decimal. Currencies: USD, EUR, GBP, JPY (no minor units), INR,
    CHF. Raises TypeError for unsupported amount/currency/locale
    types and ValueError for non-finite amounts, unsupported currency
    codes, and unsupported locales.
    """
    value = _to_decimal(amount)
    _code, symbol, minor_units = _resolve_currency(currency)
    locale_spec = _resolve_locale(locale)
    quantized = _quantize(value, minor_units)
    negative = quantized.is_signed()
    if negative:
        quantized = quantized.copy_abs()
    return _render(quantized, locale_spec, symbol, negative)
