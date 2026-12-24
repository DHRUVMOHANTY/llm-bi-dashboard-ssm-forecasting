"""
Phase 34 — trust wiring at the RENDER layer (D3 currency, D5 forecast grain).

The finding pipeline is gated in test_semantic_cognition.py; these cover the
downstream formatters that turned clean numbers into misleading display strings:
  D3 — presentation/memo KPI values used a hardcoded ₹ (OS India locale) on USD data.
  D5 — projected forecast KPIs showed a per-period value ($34.48) with no grain label,
       so it read as a collapse against the annual total.
"""
from __future__ import annotations

from schema_assembler.presentation_builder import (
    _detect_currency, _format_kpi_value, _kpi_unit,
)
from query_dashboard.builder import _forecast_grain_phrase


# ── D3: currency comes from data, defaults to USD, never a locale symbol ────────────

def test_currency_kpi_value_defaults_to_usd_not_rupee():
    assert _format_kpi_value(2328.6, "currency").startswith("$")
    assert "₹" not in _format_kpi_value(2328.6, "currency")
    assert "₹" not in _format_kpi_value(34.48, "currency")
    assert "₹" not in _format_kpi_value(1_413_750, "currency")


def test_currency_kpi_value_honours_explicit_iso():
    # When the data resolves a real currency, that symbol is used — not the OS locale.
    assert _format_kpi_value(1000.0, "currency", "EUR").startswith("€")
    assert _format_kpi_value(1000.0, "currency", "GBP").startswith("£")


def test_kpi_unit_is_iso_code_not_hardcoded_inr():
    assert _kpi_unit("currency", "Revenue") == "USD"
    assert _kpi_unit("currency", "Revenue", "EUR") == "EUR"
    # volume-like currency columns still drop the unit
    assert _kpi_unit("currency", "Unit Count") is None


def test_detect_currency_defaults_usd_without_signal():
    assert _detect_currency(None, None) == "USD"


# ── D5: projected forecast KPIs carry a per-period grain phrase (year = total) ───────

def test_forecast_grain_phrase_per_period():
    assert _forecast_grain_phrase("month") == "per month"
    assert _forecast_grain_phrase("monthly") == "per month"
    assert _forecast_grain_phrase("week") == "per week"
    assert _forecast_grain_phrase("quarter") == "per quarter"


def test_forecast_grain_phrase_annual_is_total_no_suffix():
    # Annual grain IS the total — no per-period label that would mislead.
    assert _forecast_grain_phrase("year") == ""
    assert _forecast_grain_phrase("annual") == ""
