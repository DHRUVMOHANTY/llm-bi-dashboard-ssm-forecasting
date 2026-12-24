"""
Extracts pre-structured narrative signals from the dataset:
growth leaders, decline risks, anomalies, outliers, correlations.
These are fed directly to the LLM in Phase 9c Step 2 as context.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from semantic_parser.models import (
    ColumnCorrelation,
    MeasureColumn,
    NarrativeSignal,
    NarrativeSignalType,
    TimeSeriesProfile,
)


def _pct_change_label(old: float, new: float) -> str:
    if old == 0:
        return "N/A"
    pct = (new - old) / abs(old) * 100
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.1f}%"


def _format_period(ts: pd.Timestamp) -> str:
    try:
        return ts.strftime("%b %Y")
    except Exception:
        return str(ts)


def _iqr_outliers(series: pd.Series) -> tuple[list[int], list[int]]:
    """Returns (high_outlier_indices, low_outlier_indices) using IQR method."""
    q1 = series.quantile(0.25)
    q3 = series.quantile(0.75)
    iqr = q3 - q1
    high = series[series > q3 + 1.5 * iqr].index.tolist()
    low = series[series < q1 - 1.5 * iqr].index.tolist()
    return high, low


def extract_narrative_signals(
    df: pd.DataFrame,
    measures: list[MeasureColumn],
    ts_profile: TimeSeriesProfile | None,
    correlations: list[ColumnCorrelation],
) -> list[NarrativeSignal]:
    signals: list[NarrativeSignal] = []

    kpi_measures = [m for m in measures if m.is_kpi_candidate][:3]

    for measure in kpi_measures:
        col = measure.column
        if col not in df.columns:
            continue
        series = df[col].dropna()
        if len(series) < 2:
            continue

        # ── Growth / decline from first half → second half ────────────────────
        mid = len(series) // 2
        first_half_mean = float(series.iloc[:mid].mean())
        second_half_mean = float(series.iloc[mid:].mean())

        if first_half_mean != 0:
            growth_pct = (second_half_mean - first_half_mean) / abs(first_half_mean) * 100
            if growth_pct >= 10:
                signals.append(NarrativeSignal(
                    signal_type=NarrativeSignalType.GROWTH_LEADER,
                    column=col,
                    period=None,
                    magnitude=f"+{growth_pct:.1f}%",
                    value=round(second_half_mean, 2),
                    description=f"{measure.suggested_title} grew {growth_pct:.1f}% in the second half of the dataset period.",
                ))
            elif growth_pct <= -10:
                signals.append(NarrativeSignal(
                    signal_type=NarrativeSignalType.DECLINE_RISK,
                    column=col,
                    period=None,
                    magnitude=f"{growth_pct:.1f}%",
                    value=round(second_half_mean, 2),
                    description=f"{measure.suggested_title} declined {abs(growth_pct):.1f}% in the second half of the dataset period.",
                ))

        # ── Period-over-period peak/trough ────────────────────────────────────
        if ts_profile and ts_profile.date_column in df.columns:
            try:
                dated = df[[ts_profile.date_column, col]].copy()
                dated[ts_profile.date_column] = pd.to_datetime(
                    dated[ts_profile.date_column], errors="coerce"
                )
                dated = dated.dropna()
                if len(dated) >= 3:
                    peak_idx = dated[col].idxmax()
                    peak_period = _format_period(dated.loc[peak_idx, ts_profile.date_column])
                    peak_val = float(dated.loc[peak_idx, col])

                    trough_idx = dated[col].idxmin()
                    trough_period = _format_period(dated.loc[trough_idx, ts_profile.date_column])
                    trough_val = float(dated.loc[trough_idx, col])

                    signals.append(NarrativeSignal(
                        signal_type=NarrativeSignalType.TOP_PERFORMER,
                        column=col,
                        period=peak_period,
                        magnitude=None,
                        value=round(peak_val, 2),
                        description=f"{measure.suggested_title} peaked at {peak_val:,.0f} in {peak_period}.",
                    ))
                    signals.append(NarrativeSignal(
                        signal_type=NarrativeSignalType.BOTTOM_PERFORMER,
                        column=col,
                        period=trough_period,
                        magnitude=None,
                        value=round(trough_val, 2),
                        description=f"{measure.suggested_title} was lowest at {trough_val:,.0f} in {trough_period}.",
                    ))
            except Exception:
                pass

        # ── IQR outlier detection ─────────────────────────────────────────────
        high_idx, low_idx = _iqr_outliers(series)
        if high_idx:
            val = float(series.loc[high_idx[0]])
            signals.append(NarrativeSignal(
                signal_type=NarrativeSignalType.OUTLIER_HIGH,
                column=col,
                period=None,
                magnitude=None,
                value=round(val, 2),
                description=f"{measure.suggested_title} shows {len(high_idx)} anomalously high value(s); max outlier: {val:,.0f}.",
            ))
        if low_idx:
            val = float(series.loc[low_idx[0]])
            signals.append(NarrativeSignal(
                signal_type=NarrativeSignalType.OUTLIER_LOW,
                column=col,
                period=None,
                magnitude=None,
                value=round(val, 2),
                description=f"{measure.suggested_title} shows {len(low_idx)} anomalously low value(s); min outlier: {val:,.0f}.",
            ))

    # ── Correlation signals ───────────────────────────────────────────────────
    for corr in correlations[:3]:
        if corr.strength == "strong":
            direction = "positively" if corr.pearson_r > 0 else "inversely"
            signals.append(NarrativeSignal(
                signal_type=NarrativeSignalType.CORRELATION,
                column=corr.column_a,
                period=None,
                magnitude=f"r={corr.pearson_r:.2f}",
                value=corr.pearson_r,
                description=f"{corr.column_a} and {corr.column_b} are strongly {direction} correlated (r={corr.pearson_r:.2f}).",
            ))

    # Deduplicate and cap at 12 signals
    seen: set[str] = set()
    deduped: list[NarrativeSignal] = []
    for s in signals:
        key = f"{s.signal_type}:{s.column}:{s.period}"
        if key not in seen:
            seen.add(key)
            deduped.append(s)

    return deduped[:12]
