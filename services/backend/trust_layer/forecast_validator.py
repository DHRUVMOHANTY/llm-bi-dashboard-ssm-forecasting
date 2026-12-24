"""
Phase 33.3 — Forecast Grain Validator.

The Chinook failure: Mamba SSM forecasts at monthly grain ($34.48/month).
The display shows "Projected Revenue: $34.48" with no grain label. An executive
compares this to the annual total ($2,328) and infers a -98.5% collapse.

The narrative says "-11%". Both are correct at their own grain. Neither is labeled.
The result: executives see contradictory figures that are actually consistent.

Rules:
  - Every forecast value MUST carry a grain label in display: "/month", "/week", etc.
  - If kpi_value is annual-grain and forecast_value is monthly-grain, the stated
    pct_change must reconcile: (forecast_value × 12 / kpi_value - 1) ≈ stated_pct
  - If grains are inconsistent with the stated delta, flag and correct the label.
"""
from __future__ import annotations

from dataclasses import dataclass


_GRAIN_MULTIPLIERS = {
    "day":     365,
    "daily":   365,
    "week":    52,
    "weekly":  52,
    "month":   12,
    "monthly": 12,
    "quarter": 4,
    "quarterly": 4,
    "year":    1,
    "annual":  1,
    "yearly":  1,
}

_GRAIN_SUFFIXES = {
    "day":     "/day",
    "daily":   "/day",
    "week":    "/week",
    "weekly":  "/week",
    "month":   "/month",
    "monthly": "/month",
    "quarter": "/quarter",
    "quarterly": "/quarter",
    "year":    "/year",
    "annual":  "/year",
    "yearly":  "/year",
}

# Tolerance for reconciliation check (in percentage points)
_RECONCILE_TOLERANCE = 5.0


@dataclass
class ForecastGrainResult:
    """Result of a forecast grain validation check."""
    forecast_value: float
    grain: str
    labeled_display: str          # the correct labeled display string
    requires_label: bool          # True if the grain is not "year" / "annual"
    grain_suffix: str             # "/month", "/week", etc.
    is_valid: bool = True
    warning: str = ""


@dataclass
class GrainConsistencyResult:
    """Result of reconciling kpi_value, forecast_value, and stated_pct_change."""
    kpi_value: float
    forecast_value: float
    stated_pct_change: float
    kpi_grain: str
    forecast_grain: str
    implied_pct_change: float     # what the numbers actually imply
    is_consistent: bool
    discrepancy_pct: float        # |stated - implied|
    explanation: str


def validate_forecast_grain(
    forecast_value: float,
    grain: str,
    format_hint: str = "currency",
    currency_symbol: str = "$",
) -> ForecastGrainResult:
    """
    Validate that a forecast value has the correct grain context and produce
    a properly labeled display string.

    Args:
        forecast_value: the raw numeric forecast (e.g. 34.48)
        grain: time grain of the forecast ("month", "week", "day", "year")
        format_hint: "currency" | "number" | "percent"
        currency_symbol: symbol to use for currency formatting

    Returns:
        ForecastGrainResult with labeled_display and validation status
    """
    grain_lower = (grain or "month").lower()
    suffix = _GRAIN_SUFFIXES.get(grain_lower, f"/{grain_lower}")
    requires_label = grain_lower not in ("year", "annual", "yearly")

    labeled = format_forecast_value(forecast_value, grain, format_hint, currency_symbol)

    return ForecastGrainResult(
        forecast_value=forecast_value,
        grain=grain_lower,
        labeled_display=labeled,
        requires_label=requires_label,
        grain_suffix=suffix,
        is_valid=True,
    )


def format_forecast_value(
    value: float,
    grain: str,
    format_hint: str = "currency",
    currency_symbol: str = "$",
) -> str:
    """
    Format a forecast value with its grain label.

    Examples:
      format_forecast_value(34.48, "month", "currency") → "$34.48/month"
      format_forecast_value(450, "year", "currency")    → "$450"   (annual = no suffix)
      format_forecast_value(35.28, "month", "number")   → "35.28/month"
    """
    grain_lower = (grain or "month").lower()
    suffix = _GRAIN_SUFFIXES.get(grain_lower, f"/{grain_lower}")

    if format_hint == "currency":
        if value >= 1_000_000:
            display = f"{currency_symbol}{value/1_000_000:.1f}M"
        elif value >= 1_000:
            display = f"{currency_symbol}{value/1_000:.1f}K"
        else:
            display = f"{currency_symbol}{value:.2f}"
    elif format_hint == "percent":
        display = f"{value:.1f}%"
    else:
        if value >= 1_000_000:
            display = f"{value/1_000_000:.1f}M"
        elif value >= 1_000:
            display = f"{value/1_000:.1f}K"
        else:
            display = f"{value:.1f}"

    # Annual grain never needs a suffix — it IS the total
    if grain_lower in ("year", "annual", "yearly"):
        return display

    return f"{display}{suffix}"


def check_grain_consistency(
    kpi_value: float,
    forecast_value: float,
    stated_pct_change: float,
    kpi_grain: str = "year",
    forecast_grain: str = "month",
) -> GrainConsistencyResult:
    """
    Check whether the stated % change reconciles with kpi_value and forecast_value
    at their respective grains.

    The Chinook case:
      kpi_value = 2328 (annual)
      forecast_value = 34.48 (monthly)
      stated_pct_change = -11%

      Annualized forecast: 34.48 × 12 = 413.76
      Implied change: (413.76 - 2328) / 2328 = -82.2%
      Discrepancy: |-11 - (-82.2)| = 71.2pp → inconsistent

    But if both are monthly grain:
      kpi_value = 37.62 (monthly avg)
      forecast_value = 34.48 (monthly)
      Implied change: (34.48 - 37.62) / 37.62 = -8.3%
      Discrepancy: |-11 - (-8.3)| = 2.7pp → consistent (within tolerance)
    """
    kpi_mult = _GRAIN_MULTIPLIERS.get(kpi_grain.lower(), 1)
    fc_mult = _GRAIN_MULTIPLIERS.get(forecast_grain.lower(), 1)

    # Convert both to annual for comparison
    kpi_annual = kpi_value * kpi_mult
    fc_annual = forecast_value * fc_mult

    if kpi_annual == 0:
        return GrainConsistencyResult(
            kpi_value=kpi_value, forecast_value=forecast_value,
            stated_pct_change=stated_pct_change,
            kpi_grain=kpi_grain, forecast_grain=forecast_grain,
            implied_pct_change=0.0, is_consistent=True,
            discrepancy_pct=0.0,
            explanation="KPI value is zero; cannot compute implied change.",
        )

    implied_pct = (fc_annual - kpi_annual) / kpi_annual * 100.0
    discrepancy = abs(stated_pct_change - implied_pct)
    consistent = discrepancy <= _RECONCILE_TOLERANCE

    if consistent:
        explanation = (
            f"Stated {stated_pct_change:.1f}% reconciles with "
            f"annualized values: KPI {kpi_annual:.0f} → Forecast {fc_annual:.0f} "
            f"= {implied_pct:.1f}% (within {_RECONCILE_TOLERANCE}pp tolerance)."
        )
    else:
        explanation = (
            f"GRAIN MISMATCH: Stated change is {stated_pct_change:.1f}% but "
            f"annualized values imply {implied_pct:.1f}% "
            f"(discrepancy: {discrepancy:.1f}pp). "
            f"KPI grain='{kpi_grain}' value={kpi_value:.2f}, "
            f"Forecast grain='{forecast_grain}' value={forecast_value:.2f}. "
            f"Add grain labels to forecast display: "
            f"'{format_forecast_value(forecast_value, forecast_grain)}'."
        )

    return GrainConsistencyResult(
        kpi_value=kpi_value, forecast_value=forecast_value,
        stated_pct_change=stated_pct_change,
        kpi_grain=kpi_grain, forecast_grain=forecast_grain,
        implied_pct_change=round(implied_pct, 1),
        is_consistent=consistent,
        discrepancy_pct=round(discrepancy, 1),
        explanation=explanation,
    )
