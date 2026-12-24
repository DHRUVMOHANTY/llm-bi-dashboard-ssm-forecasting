"""
Phase 33.6 — Archetype Calibration via Z-Score.

The Chinook failure: Revenue oscillated ±7% annually for 5 years.
A -3.7% move triggered `risk_alert`. The entire deck, memo, and narrative
became a crisis document about a stable business.

Root cause: `select_archetype()` compares delta_pct against a fixed threshold (8%)
with no reference to the metric's own historical volatility. On a low-volatility
dataset, even small swings cross the threshold.

Fix: normalize the signal by historical standard deviation before archetype selection.

z_score = |delta_pct| / historical_std

z < 1.0  → steady_state  (signal is within the metric's own noise band)
1 ≤ z < 2.0 → watchlist  (elevated but not statistically unusual)
z ≥ 2.0  → genuine signal (archetype may be risk_alert / growth_story)

If historical_std cannot be computed (insufficient data), fall back to the existing
polarity-based logic. This validator is additive, not a replacement.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass


_Z_STEADY_STATE = 1.0    # below this: noise, not signal
_Z_WATCHLIST = 2.0       # between these: elevated, stay cautious
_MIN_HISTORY = 3         # minimum data points to compute std reliably

# Absolute minimum delta to ever trigger risk_alert (regardless of z-score)
# A -0.5% change on a volatile metric is not a crisis.
_MIN_ABSOLUTE_DELTA = 5.0  # percentage points


@dataclass
class ArchetypeCalibration:
    """Result of archetype calibration check."""
    raw_delta_pct: float
    historical_std: float           # std of historical YoY changes; 0 if unavailable
    z_score: float                  # normalized signal strength
    calibration_zone: str           # "steady_state" | "watchlist" | "signal"
    original_archetype: str         # what the naive planner selected
    calibrated_archetype: str       # what trust layer recommends
    override_applied: bool          # True if calibration changed the archetype
    reason: str


def calibrate_archetype(
    proposed_archetype: str,
    delta_pct: float | None,
    historical_values: list[float] | None = None,
    historical_deltas: list[float] | None = None,
) -> ArchetypeCalibration:
    """
    Check whether the proposed archetype is warranted by the signal strength.

    Args:
        proposed_archetype: what narrative_planner.select_archetype() returned
        delta_pct: the primary metric's YoY change (%)
        historical_values: raw historical period values (computes std internally)
        historical_deltas: pre-computed YoY deltas if available

    Returns:
        ArchetypeCalibration with calibrated_archetype recommendation.
        Caller must decide whether to apply the override.
    """
    delta = delta_pct or 0.0
    abs_delta = abs(delta)

    # Compute historical std
    std = _compute_std(historical_values, historical_deltas)

    # If we have no historical context, trust the polarity-based selection
    if std is None or std < 0.001:
        return ArchetypeCalibration(
            raw_delta_pct=delta,
            historical_std=0.0,
            z_score=0.0,
            calibration_zone="unknown",
            original_archetype=proposed_archetype,
            calibrated_archetype=proposed_archetype,
            override_applied=False,
            reason="Insufficient historical data for z-score calibration; "
                   "archetype unchanged.",
        )

    z = abs_delta / std

    # Determine zone
    if z < _Z_STEADY_STATE or abs_delta < _MIN_ABSOLUTE_DELTA:
        zone = "steady_state"
    elif z < _Z_WATCHLIST:
        zone = "watchlist"
    else:
        zone = "signal"

    # Apply calibration
    calibrated = proposed_archetype
    override = False
    reason = (
        f"Signal: {delta:+.1f}%, Historical σ: {std:.1f}%, "
        f"Z-score: {z:.2f} → zone '{zone}'"
    )

    if zone == "steady_state" and proposed_archetype in ("risk_alert", "growth_story"):
        calibrated = "steady_state"
        override = True
        reason += (
            f". Override: z={z:.2f} < {_Z_STEADY_STATE} means the {delta:+.1f}% move "
            f"is within the metric's own noise band (σ={std:.1f}%). "
            f"Selecting 'steady_state' instead of '{proposed_archetype}'."
        )
    elif zone == "watchlist" and proposed_archetype == "risk_alert":
        calibrated = "steady_state"
        override = True
        reason += (
            f". Override: z={z:.2f} is elevated but < {_Z_WATCHLIST}. "
            f"'risk_alert' requires a statistically unusual signal. "
            f"Selecting 'steady_state'."
        )
    else:
        reason += f". No override: '{proposed_archetype}' is appropriate for zone '{zone}'."

    return ArchetypeCalibration(
        raw_delta_pct=delta,
        historical_std=round(std, 2),
        z_score=round(z, 2),
        calibration_zone=zone,
        original_archetype=proposed_archetype,
        calibrated_archetype=calibrated,
        override_applied=override,
        reason=reason,
    )


def _compute_std(
    historical_values: list[float] | None,
    historical_deltas: list[float] | None,
) -> float | None:
    """
    Compute the standard deviation of YoY changes from historical data.

    Tries historical_deltas first (already YoY), then computes from raw values.
    Returns None if insufficient data.
    """
    # Prefer pre-computed deltas
    if historical_deltas and len(historical_deltas) >= _MIN_HISTORY:
        try:
            return statistics.stdev(historical_deltas)
        except statistics.StatisticsError:
            pass

    # Compute from raw historical values
    if historical_values and len(historical_values) >= _MIN_HISTORY + 1:
        try:
            # Compute period-over-period % changes
            pct_changes: list[float] = []
            for i in range(1, len(historical_values)):
                prev = historical_values[i - 1]
                curr = historical_values[i]
                if prev and abs(prev) > 0.001:
                    pct_changes.append((curr - prev) / abs(prev) * 100.0)
            if len(pct_changes) >= _MIN_HISTORY:
                return statistics.stdev(pct_changes)
        except (statistics.StatisticsError, ZeroDivisionError):
            pass

    return None


def extract_historical_from_signals(signals: list) -> dict[str, list[float]]:
    """
    Extract historical delta_pct values per metric from a list of BusinessSignal or
    Finding objects. Used to build historical context for calibration.

    Returns dict[metric, list[delta_pct]] for metrics with ≥ _MIN_HISTORY entries.
    """
    # In the current architecture, each signal carries only the current delta_pct.
    # Multi-period historical deltas come from the ForecastResult.historical list.
    # This function extracts what's available from the signal list.
    by_metric: dict[str, list[float]] = {}
    for sig in signals or []:
        metric = getattr(sig, "metric", None) or (
            sig.get("metric") if isinstance(sig, dict) else None
        )
        delta = getattr(sig, "delta_pct", None) or (
            sig.get("delta_pct") if isinstance(sig, dict) else None
        )
        if metric and delta is not None:
            by_metric.setdefault(metric, []).append(float(delta))
    return by_metric


def calibrate_from_bundle(proposed_archetype: str, bundle) -> ArchetypeCalibration:
    """
    Convenience: calibrate archetype using data from an AnalyticsBundle.

    Extracts the lead metric's historical series from the ForecastResult
    to compute the historical volatility.
    """
    figures = getattr(bundle, "figures", None)
    forecasts = getattr(bundle, "forecasts", None) or {}

    # Find lead metric delta
    lead_delta: float | None = None
    historical: list[float] | None = None

    if figures is not None:
        lead = getattr(figures, "lead_forecast_metric", None)
        if lead:
            fig = figures.get(lead)
            if fig:
                lead_delta = getattr(fig, "delta_pct", None)
            fc = forecasts.get(lead)
            if fc:
                historical = list(getattr(fc, "historical", None) or [])

    if lead_delta is None and figures is not None:
        # Fallback: use first figure with a delta
        for m, fig in figures.figures.items():
            d = getattr(fig, "delta_pct", None)
            if d is not None:
                lead_delta = d
                fc = forecasts.get(m)
                if fc:
                    historical = list(getattr(fc, "historical", None) or [])
                break

    return calibrate_archetype(
        proposed_archetype=proposed_archetype,
        delta_pct=lead_delta,
        historical_values=historical,
    )
