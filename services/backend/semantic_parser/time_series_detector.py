"""
Detects time-series structure: frequency, continuity, seasonality, forecast readiness.
Uses median inter-record delta for frequency detection — more robust than row count ÷ date range.
"""

from __future__ import annotations
from typing import Any

import numpy as np
import pandas as pd

from semantic_parser.models import (
    DataFrequency,
    ForecastCandidate,
    TimeSeriesProfile,
)


def _detect_frequency(deltas_days: np.ndarray) -> DataFrequency:
    if len(deltas_days) == 0:
        return DataFrequency.UNKNOWN
    median = float(np.median(deltas_days))
    if median < 3:
        return DataFrequency.DAILY
    if 5 <= median <= 9:
        return DataFrequency.WEEKLY
    if 25 <= median <= 35:
        return DataFrequency.MONTHLY
    if 85 <= median <= 100:
        return DataFrequency.QUARTERLY
    if 350 <= median <= 380:
        return DataFrequency.YEARLY
    return DataFrequency.IRREGULAR


def _seasonality_score(series: pd.Series, freq: DataFrequency) -> float | None:
    """
    Autocorrelation at lag 12 for monthly data (or lag 4 for quarterly).
    Returns None if insufficient data.
    """
    lag = None
    if freq == DataFrequency.MONTHLY and len(series) >= 24:
        lag = 12
    elif freq == DataFrequency.QUARTERLY and len(series) >= 8:
        lag = 4
    elif freq == DataFrequency.WEEKLY and len(series) >= 52:
        lag = 52
    if lag is None:
        return None
    try:
        corr = float(series.autocorr(lag=lag))
        return round(abs(corr), 4) if not np.isnan(corr) else None
    except Exception:
        return None


def _count_gaps(date_series: pd.Series, freq: DataFrequency) -> int:
    """Count missing expected periods."""
    if freq not in (DataFrequency.DAILY, DataFrequency.WEEKLY,
                    DataFrequency.MONTHLY, DataFrequency.QUARTERLY):
        return 0
    try:
        freq_str = {
            DataFrequency.DAILY: "D",
            DataFrequency.WEEKLY: "W",
            DataFrequency.MONTHLY: "MS",
            DataFrequency.QUARTERLY: "QS",
        }[freq]
        expected = pd.date_range(start=date_series.min(), end=date_series.max(), freq=freq_str)
        actual_set = set(date_series.dt.to_period(freq_str[0]).astype(str))
        expected_set = set(expected.to_period(freq_str[0]).astype(str))
        return max(0, len(expected_set) - len(actual_set))
    except Exception:
        return 0


def detect_time_series(
    df: pd.DataFrame,
    columns_metadata: list[dict[str, Any]],
) -> TimeSeriesProfile | None:
    """
    Finds the best date column and builds a TimeSeriesProfile.
    Returns None if no temporal column is found.
    """
    temporal_cols = [c["name"] for c in columns_metadata if c.get("dtype") == "temporal"]
    if not temporal_cols:
        return None

    # Pick the date column with the most non-null values
    date_col = max(
        (c for c in temporal_cols if c in df.columns),
        key=lambda c: df[c].dropna().shape[0],
        default=None,
    )
    if date_col is None:
        return None

    try:
        dates = pd.to_datetime(df[date_col].dropna(), errors="coerce")
        dates = dates.dropna()
        # Strip timezone — .dt.to_period() throws on tz-aware series
        if dates.dt.tz is not None:
            dates = dates.dt.tz_localize(None)
        dates = dates.sort_values().reset_index(drop=True)
    except Exception:
        return None

    if len(dates) < 2:
        return None

    # Use unique dates for frequency/gap detection.
    # Panel data (multiple rows per date) has median inter-row delta = 0 and would
    # always be detected as DAILY without this deduplication step.
    unique_dates = dates.drop_duplicates().sort_values().reset_index(drop=True)
    if len(unique_dates) < 2:
        return None

    deltas = np.diff(unique_dates.values).astype("timedelta64[D]").astype(float)
    freq = _detect_frequency(deltas)
    gap_count = _count_gaps(unique_dates, freq)
    date_range_days = int((unique_dates.iloc[-1] - unique_dates.iloc[0]).days)

    # Forecast readiness: ≥10 unique time periods, ≤30% gap rate, known regular freq.
    # IRREGULAR is explicitly excluded — Mamba SSM requires evenly-spaced inputs.
    gap_rate = gap_count / max(len(unique_dates), 1)
    is_forecast_ready = (
        len(unique_dates) >= 10
        and gap_rate <= 0.30
        and freq not in (DataFrequency.UNKNOWN, DataFrequency.IRREGULAR)
    )

    # Seasonality: compute on numeric columns aggregated by date
    seasonality_strength: float | None = None
    seasonal = False
    numeric_cols = [c["name"] for c in columns_metadata if c.get("dtype") == "numeric"]
    if numeric_cols and freq in (DataFrequency.MONTHLY, DataFrequency.QUARTERLY, DataFrequency.WEEKLY):
        first_numeric = next((c for c in numeric_cols if c in df.columns), None)
        if first_numeric is not None:
            try:
                grouped = df.groupby(date_col)[first_numeric].sum()
                strength = _seasonality_score(grouped, freq)
                if strength is not None:
                    seasonality_strength = strength
                    seasonal = strength > 0.5
            except Exception:
                pass

    return TimeSeriesProfile(
        date_column=date_col,
        frequency=freq,
        record_count=len(unique_dates),   # unique time periods, not raw row count
        date_range_days=date_range_days,
        has_gaps=gap_count > 0,
        gap_count=gap_count,
        is_forecast_ready=is_forecast_ready,
        seasonal=seasonal,
        seasonality_strength=seasonality_strength,
    )


def detect_forecast_candidates(
    df: pd.DataFrame,
    columns_metadata: list[dict[str, Any]],
    ts_profile: TimeSeriesProfile | None,
    kpi_columns: list[str],
) -> list[ForecastCandidate]:
    """
    Identifies which numeric columns are worth forecasting.
    KPI candidates with enough data get highest confidence.
    """
    if ts_profile is None or not ts_profile.is_forecast_ready:
        return []

    numeric_cols = [c["name"] for c in columns_metadata if c.get("dtype") == "numeric"]
    candidates: list[ForecastCandidate] = []

    for col in numeric_cols:
        if col not in df.columns:
            continue
        series = df[col].dropna()
        n = len(series)
        if n < 4:
            continue

        null_rate = df[col].isna().sum() / max(len(df), 1)
        if null_rate > 0.5:
            continue

        # Confidence: KPI columns score higher
        base_confidence = 0.5
        if col in kpi_columns:
            base_confidence += 0.3
        # More data → higher confidence
        length_bonus = min((n - 4) / 100, 0.2)
        confidence = round(min(base_confidence + length_bonus, 1.0), 3)

        # Suggest horizon: 1 seasonal period ahead, capped at 12
        horizon_map = {
            DataFrequency.DAILY: 30,
            DataFrequency.WEEKLY: 12,
            DataFrequency.MONTHLY: 6,
            DataFrequency.QUARTERLY: 4,
            DataFrequency.YEARLY: 2,
        }
        suggested_horizon = horizon_map.get(ts_profile.frequency, 6)

        freq_label = ts_profile.frequency.value
        reason = (
            f"{n} {freq_label} data points"
            f"{', seasonal pattern detected' if ts_profile.seasonal else ''}"
            f"{', KPI column' if col in kpi_columns else ''}"
        )

        candidates.append(ForecastCandidate(
            column=col,
            confidence=confidence,
            reason=reason,
            suggested_horizon=suggested_horizon,
        ))

    candidates.sort(key=lambda c: c.confidence, reverse=True)
    return candidates
