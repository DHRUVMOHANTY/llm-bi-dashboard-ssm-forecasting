"""
Phase 69, Module 5 — Strategic Pattern Detection.

Classifies a metric's trend SHAPE from its own historical series (``ForecastSeries.historical`` —
the SAME series Mamba/the forecast section already reads; no new data collection) into one of ten
named shapes, instead of narrating a bare "increased"/"decreased". Every classification is a
deterministic function of period-over-period deltas: no LLM, no fitted model beyond simple
first/second-difference and coefficient-of-variation arithmetic.
"""
from __future__ import annotations

import statistics

from .models import (
    PATTERN_ACCELERATION, PATTERN_CONTRACTION, PATTERN_DECELERATION, PATTERN_EFFICIENCY_GAIN,
    PATTERN_EFFICIENCY_LOSS, PATTERN_EXPANSION, PATTERN_PLATEAU, PATTERN_RECOVERY,
    PATTERN_STRUCTURAL_SHIFT, PATTERN_VOLATILITY, StrategicPattern,
)

_MIN_POINTS = 4
_FLAT_SLOPE_PCT = 1.5          # |avg period-over-period %Δ| below this = plateau
_VOLATILITY_CV = 0.35          # coefficient of variation above this = volatility
_STRUCTURAL_JUMP_PCT = 40.0    # a single-period jump this large = structural shift


def _pct_deltas(series: list[float]) -> list[float]:
    out = []
    for a, b in zip(series, series[1:]):
        if a:
            out.append((b - a) / abs(a) * 100.0)
        else:
            out.append(0.0)
    return out


def classify_shape(series: list[float]) -> tuple[str, str] | None:
    """(shape, evidence sentence) for a historical series, or ``None`` when too short to classify
    (honest absence, never a guessed shape from < 4 points)."""
    if len(series) < _MIN_POINTS:
        return None
    deltas = _pct_deltas(series)
    if not deltas:
        return None
    mean = statistics.fmean(series)
    stdev = statistics.pstdev(series) if len(series) > 1 else 0.0
    cv = (stdev / abs(mean)) if mean else 0.0

    last_jump = deltas[-1]
    if abs(last_jump) >= _STRUCTURAL_JUMP_PCT:
        return PATTERN_STRUCTURAL_SHIFT, (
            f"the latest period moved {last_jump:+.0f}% in one step — a level shift, not a trend")

    if cv >= _VOLATILITY_CV:
        return PATTERN_VOLATILITY, (
            f"period-to-period swings average {cv * 100:.0f}% of the series mean — no stable trend")

    first_half = deltas[: len(deltas) // 2] or deltas
    second_half = deltas[len(deltas) // 2:]
    avg_first = statistics.fmean(first_half)
    avg_second = statistics.fmean(second_half)

    if abs(avg_second) <= _FLAT_SLOPE_PCT and abs(avg_first) <= _FLAT_SLOPE_PCT:
        return PATTERN_PLATEAU, (
            f"average period-over-period change is {avg_second:+.1f}% — the series has levelled off")

    if avg_first < 0 and avg_second > 0 and abs(avg_second) > _FLAT_SLOPE_PCT:
        return PATTERN_RECOVERY, (
            f"the trend turned from {avg_first:+.1f}% to {avg_second:+.1f}% per period — declining, "
            f"now recovering")

    if avg_first > 0 and avg_second < 0:
        return PATTERN_CONTRACTION, (
            f"the trend turned from {avg_first:+.1f}% to {avg_second:+.1f}% per period — growth has "
            f"reversed into contraction")

    if avg_second > 0 and avg_second > avg_first * 1.3 and avg_first > 0:
        return PATTERN_ACCELERATION, (
            f"period-over-period growth rose from {avg_first:+.1f}% to {avg_second:+.1f}% — the "
            f"rate of change is itself increasing")

    if avg_second > 0 and avg_first > 0 and avg_second < avg_first * 0.7:
        return PATTERN_DECELERATION, (
            f"period-over-period growth slowed from {avg_first:+.1f}% to {avg_second:+.1f}% — still "
            f"growing, but at a falling rate")

    if avg_second > _FLAT_SLOPE_PCT:
        return PATTERN_EXPANSION, f"average period-over-period change is {avg_second:+.1f}% — sustained growth"

    if avg_second < -_FLAT_SLOPE_PCT:
        return PATTERN_CONTRACTION, f"average period-over-period change is {avg_second:+.1f}% — sustained decline"

    return None


def detect_patterns(metric: str, bundle) -> list[StrategicPattern]:
    """The strategic pattern for ``metric`` from ``bundle.forecasts[metric].historical`` (whichever
    series is the "overall"/first entry) — empty when no forecast series is available."""
    forecasts = getattr(bundle, "forecasts", None) or {}
    result = forecasts.get(metric)
    if result is None:
        return []
    series_list = getattr(result, "series", None)
    if not series_list:
        return []
    historical = list(getattr(series_list[0], "historical", None) or [])
    classified = classify_shape(historical)
    if classified is None:
        return []
    shape, evidence = classified
    return [StrategicPattern(metric=metric, shape=shape, evidence=evidence)]


def efficiency_shape(numerator_series: list[float], denominator_series: list[float]) -> str | None:
    """PATTERN_EFFICIENCY_GAIN/LOSS when a ratio (numerator/denominator, e.g. output/payroll)
    trends up/down materially — distinct from either series' own shape. None when either series is
    too short or the denominator is ever zero (never divides by zero, never guesses)."""
    n = len(numerator_series)
    if n < _MIN_POINTS or n != len(denominator_series) or any(d == 0 for d in denominator_series):
        return None
    ratios = [num / den for num, den in zip(numerator_series, denominator_series)]
    deltas = _pct_deltas(ratios)
    if not deltas:
        return None
    avg = statistics.fmean(deltas)
    if avg > _FLAT_SLOPE_PCT:
        return PATTERN_EFFICIENCY_GAIN
    if avg < -_FLAT_SLOPE_PCT:
        return PATTERN_EFFICIENCY_LOSS
    return None
