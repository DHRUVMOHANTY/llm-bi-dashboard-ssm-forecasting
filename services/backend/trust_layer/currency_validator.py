"""
Phase 33.4 — Currency Validator.

The Chinook failure: Windows locale was India → the system displayed ₹ (INR)
for a USD music store database. Chinook has UnitPrice at $0.99/$1.99 — clearly USD.

Priority chain (never uses OS locale):
  1. Explicit currency column in dataset (e.g. "currency", "Currency", "iso_currency")
  2. Schema metadata / connector config
  3. Value-range inference (0.99 / 1.99 pricing → likely USD not JPY not IDR)
  4. Column name hints ("usd_amount", "eur_revenue")
  5. Default: USD

ISO codes and symbols supported for display.
"""
from __future__ import annotations

import re
from typing import Any

_CURRENCY_SYMBOLS: dict[str, str] = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "JPY": "¥",
    "INR": "₹",
    "CNY": "¥",
    "AUD": "A$",
    "CAD": "C$",
    "CHF": "Fr",
    "KRW": "₩",
    "BRL": "R$",
    "MXN": "MX$",
    "SGD": "S$",
    "HKD": "HK$",
    "NOK": "kr",
    "SEK": "kr",
    "DKK": "kr",
    "NZD": "NZ$",
    "ZAR": "R",
    "RUB": "₽",
    "TRY": "₺",
    "AED": "د.إ",
    "SAR": "﷼",
    "THB": "฿",
    "MYR": "RM",
    "IDR": "Rp",
    "PHP": "₱",
    "VND": "₫",
}

_DEFAULT_CURRENCY = "USD"

# Column names that suggest an explicit currency column
_CURRENCY_COLUMN_NAMES = frozenset({
    "currency", "currency_code", "iso_currency", "transaction_currency",
    "billing_currency", "payment_currency", "currency_type",
})

# Column name hints that embed the ISO code
_COLUMN_CODE_HINTS: list[tuple[str, str]] = [
    ("usd", "USD"), ("eur", "EUR"), ("gbp", "GBP"), ("jpy", "JPY"),
    ("inr", "INR"), ("cny", "CNY"), ("aud", "AUD"), ("cad", "CAD"),
    ("chf", "CHF"), ("brl", "BRL"), ("mxn", "MXN"),
]

# Value range heuristics: if avg transaction value is in this range, likely currency
# These are mutually exclusive ranges for common currencies.
# JPY/KRW/IDR transactions are typically in hundreds/thousands, not cents.
_HIGH_UNIT_CURRENCIES = frozenset({"JPY", "KRW", "IDR", "VND", "CLP"})


def detect_currency(
    column_names: list[str] | None = None,
    sample_values: list[float] | None = None,
    schema_currency: str | None = None,
    connector_config: dict | None = None,
) -> str:
    """
    Detect the correct currency ISO code for a dataset.

    Priority:
    1. schema_currency (explicit from connector/schema metadata)
    2. connector_config["currency"] if set
    3. currency column found in column_names with a known ISO value
    4. column name hint (e.g., "usd_amount" → USD)
    5. value range inference from sample_values
    6. USD (default)

    Returns ISO code: "USD", "EUR", "GBP", etc.
    """
    # Priority 1: explicit schema currency
    if schema_currency:
        code = schema_currency.strip().upper()
        if code in _CURRENCY_SYMBOLS:
            return code

    # Priority 2: connector config
    if connector_config:
        cfg_code = (connector_config.get("currency") or "").strip().upper()
        if cfg_code in _CURRENCY_SYMBOLS:
            return cfg_code

    # Priority 3 & 4: column name analysis
    if column_names:
        for col in column_names:
            col_lower = col.lower().strip()
            # Check for explicit currency column
            if col_lower in _CURRENCY_COLUMN_NAMES:
                # Can't read the actual column values here, but signal USD default
                # Caller should pass sample_values from this column
                pass
            # Check column name code hints
            for hint, code in _COLUMN_CODE_HINTS:
                if hint in col_lower and col_lower not in ("country", "countries"):
                    return code

    # Priority 5: value range inference
    if sample_values:
        code = _infer_from_values(sample_values)
        if code:
            return code

    # Priority 6: default USD
    return _DEFAULT_CURRENCY


def _infer_from_values(values: list[float]) -> str | None:
    """
    Infer currency from transaction value distribution.

    Chinook UnitPrice is $0.99 or $1.99 → clearly a low-unit currency (USD/EUR/GBP).
    JPY transactions are typically ¥500–¥5,000.
    IDR transactions are typically Rp 10,000–Rp 500,000.

    This is a rough heuristic — only excludes obviously wrong currencies.
    Returns None if inference is uncertain.
    """
    if not values:
        return None

    clean = [v for v in values if v is not None and v > 0]
    if not clean:
        return None

    avg = sum(clean) / len(clean)
    median = sorted(clean)[len(clean) // 2]

    # Very small unit values (< 5) strongly suggest USD/EUR/GBP pricing
    if median < 5:
        return "USD"

    # Values in the hundreds — could be many currencies, can't narrow down
    if 5 <= median <= 500:
        return None  # uncertain — don't guess beyond USD default

    # Very large values (> 1000) suggest high-unit currencies
    if median > 1000:
        return None  # could be JPY, KRW, IDR — need explicit column

    return None


def get_currency_symbol(iso_code: str) -> str:
    """Return the display symbol for an ISO currency code. Defaults to '$'."""
    return _CURRENCY_SYMBOLS.get((iso_code or "USD").upper(), "$")


def format_currency_value(
    value: float,
    iso_code: str = "USD",
    compact: bool = True,
) -> str:
    """
    Format a value with the correct currency symbol.

    Args:
        value: numeric value
        iso_code: ISO currency code
        compact: if True, use K/M/B suffixes for large numbers

    Examples:
        format_currency_value(2328.60, "USD") → "$2.3K"
        format_currency_value(34.48, "USD")   → "$34.48"
        format_currency_value(1413750, "USD") → "$1.4M"
    """
    symbol = get_currency_symbol(iso_code)

    if compact:
        if abs(value) >= 1_000_000_000:
            return f"{symbol}{value/1_000_000_000:.1f}B"
        if abs(value) >= 1_000_000:
            return f"{symbol}{value/1_000_000:.1f}M"
        if abs(value) >= 1_000:
            return f"{symbol}{value/1_000:.1f}K"

    if abs(value) >= 100:
        return f"{symbol}{value:.0f}"
    return f"{symbol}{value:.2f}"


def validate_currency_display(displayed_symbol: str, expected_iso: str) -> tuple[bool, str]:
    """
    Validate that the symbol shown in the UI matches the expected currency.

    Returns (is_valid, error_message).
    """
    expected_symbol = get_currency_symbol(expected_iso)
    if displayed_symbol == expected_symbol:
        return True, ""

    # Special case: both $ variants
    if displayed_symbol in ("$", "US$") and expected_iso == "USD":
        return True, ""

    return False, (
        f"Currency mismatch: displaying '{displayed_symbol}' but expected "
        f"'{expected_symbol}' ({expected_iso}). "
        f"Currency must be derived from dataset schema, not OS locale."
    )
