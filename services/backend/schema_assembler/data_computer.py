"""
Computes widget computedData from a DataFrame + SemanticMetadata.

All values come from actual data — no mock or hardcoded numbers.
Every function is safe: returns an empty/zero struct on any computation error.
"""
from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from semantic_parser.models import (
    AggregationStrategy,
    ChartType,
    MeasureColumn,
    SemanticMetadata,
    VizRecommendation,
)
from schema_assembler.models import (
    ChartComputedData,
    ForecastComputedData,
    KpiComputedData,
    TableComputedData,
)

logger = logging.getLogger(__name__)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _agg(series: pd.Series, strategy: AggregationStrategy) -> float:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if len(s) == 0:
        return 0.0
    if strategy == AggregationStrategy.SUM:
        return float(s.sum())
    if strategy == AggregationStrategy.AVG:
        return float(s.mean())
    if strategy == AggregationStrategy.COUNT:
        return float(len(s))
    if strategy == AggregationStrategy.MAX:
        return float(s.max())
    if strategy == AggregationStrategy.MIN:
        return float(s.min())
    return float(s.sum())


def _to_period_grouped(
    df: pd.DataFrame,
    date_col: str,
    value_col: str,
    strategy: AggregationStrategy,
    period_freq: str = "M",
) -> tuple[list[str], list[float]]:
    """Group df by calendar period and aggregate value_col. Returns (labels, values)."""
    df2 = df[[date_col, value_col]].copy()
    df2["__date__"] = pd.to_datetime(df2[date_col], errors="coerce")
    df2 = df2.dropna(subset=["__date__"]).sort_values("__date__")
    df2["__period__"] = df2["__date__"].dt.to_period(period_freq)
    grouped = (
        df2.groupby("__period__")[value_col]
        .apply(lambda s: _agg(pd.to_numeric(s, errors="coerce"), strategy))
        .sort_index()
    )
    labels = [str(p) for p in grouped.index]
    values = [round(float(v), 2) for v in grouped.values]
    return labels, values


# ── KPI ────────────────────────────────────────────────────────────────────────

def compute_kpi_data(
    df: pd.DataFrame,
    measure: MeasureColumn,
    metadata: SemanticMetadata,
) -> KpiComputedData:
    col = measure.column
    if col not in df.columns:
        return KpiComputedData(value=0.0)

    try:
        series = pd.to_numeric(df[col], errors="coerce")
        value = _agg(series, measure.aggregation)

        # Period comparison: second half vs first half of dataset
        # Keeps value = total; change_pct = (second_half - first_half) / first_half
        mid = max(1, len(df) // 2)
        prev_series = pd.to_numeric(df.iloc[:mid][col], errors="coerce")
        curr_series = pd.to_numeric(df.iloc[mid:][col], errors="coerce")
        previous_value: float | None = _agg(prev_series, measure.aggregation) if mid > 0 else None
        current_half: float = _agg(curr_series, measure.aggregation) if len(curr_series) > 0 else value

        change: float | None = None
        change_pct: float | None = None
        if previous_value is not None:
            change = current_half - previous_value
            if previous_value != 0:
                change_pct = (change / previous_value) * 100

        # Sparkline: monthly groupby if date exists, else evenly sampled 12 points
        sparkline: list[float] | None = None
        ts = metadata.time_series
        if ts and ts.date_column in df.columns:
            try:
                _, spark_vals = _to_period_grouped(df, ts.date_column, col, measure.aggregation)
                sparkline = spark_vals[-24:]  # last 24 periods max
            except Exception:
                pass

        if not sparkline:
            s_clean = series.dropna()
            step = max(1, len(s_clean) // 12)
            sparkline = [round(float(v), 2) for v in s_clean.iloc[::step][:12].tolist()] or None

        return KpiComputedData(
            value=round(value, 2),
            previousValue=round(previous_value, 2) if previous_value is not None else None,
            change=round(change, 2) if change is not None else None,
            changePercent=round(change_pct, 1) if change_pct is not None else None,
            sparkline=sparkline,
        )
    except Exception as exc:
        logger.warning("KPI compute failed for %s: %s", col, exc)
        return KpiComputedData(value=0.0)


# ── Chart ──────────────────────────────────────────────────────────────────────

def compute_chart_data(
    df: pd.DataFrame,
    viz: VizRecommendation,
    metadata: SemanticMetadata,
    override_chart_type: ChartType | None = None,
) -> ChartComputedData:
    chart_type = override_chart_type if override_chart_type is not None else viz.chart_type
    x_col = viz.x_column
    y_col = viz.y_column
    group_col = viz.group_by

    try:
        # ── Donut / pie ──────────────────────────────────────────────────────
        if chart_type in (ChartType.DONUT, ChartType.PIE):
            if x_col and y_col and x_col in df.columns and y_col in df.columns:
                grouped = (
                    df.groupby(x_col)[y_col]
                    .apply(lambda s: float(pd.to_numeric(s, errors="coerce").sum()))
                    .sort_values(ascending=False)
                    .head(8)
                )
                return ChartComputedData(
                    items=[
                        {"name": str(k), "value": round(float(v), 2)}
                        for k, v in grouped.items()
                    ]
                )

        # ── Treemap: same shape as donut ──────────────────────────────────────
        if chart_type == ChartType.TREEMAP:
            if x_col and y_col and x_col in df.columns and y_col in df.columns:
                grouped = (
                    df.groupby(x_col)[y_col]
                    .apply(lambda s: float(pd.to_numeric(s, errors="coerce").sum()))
                    .sort_values(ascending=False)
                    .head(12)
                )
                return ChartComputedData(
                    items=[
                        {"name": str(k), "value": round(float(v), 2)}
                        for k, v in grouped.items()
                    ]
                )

        # ── Scatter ───────────────────────────────────────────────────────────
        if chart_type == ChartType.SCATTER:
            if x_col and y_col and x_col in df.columns and y_col in df.columns:
                x_vals = pd.to_numeric(df[x_col], errors="coerce").fillna(0).round(2).tolist()
                y_vals = pd.to_numeric(df[y_col], errors="coerce").fillna(0).round(2).tolist()
                data = [[round(float(x), 2), round(float(y), 2)] for x, y in zip(x_vals, y_vals)][:500]
                return ChartComputedData(series=[{"name": f"{x_col} vs {y_col}", "data": data}])

        # ── Temporal x-axis (line / area / stacked_bar with dates) ───────────
        ts = metadata.time_series
        is_temporal = bool(ts and x_col and x_col == ts.date_column and x_col in df.columns)

        if is_temporal and y_col and y_col in df.columns:
            # Figure out period frequency from time-series profile
            freq_map = {"daily": "D", "weekly": "W", "monthly": "M", "quarterly": "Q", "yearly": "Y"}
            period_freq = freq_map.get(ts.frequency.value, "M")  # type: ignore[union-attr]

            if group_col and group_col in df.columns:
                # Multi-series: one line per group value
                top_groups = (
                    df[group_col].value_counts().head(5).index.tolist()
                )
                series_list = []
                labels_ref: list[str] = []
                for grp in top_groups:
                    sub = df[df[group_col] == grp]
                    labels, vals = _to_period_grouped(sub, x_col, y_col, AggregationStrategy.SUM, period_freq)
                    if not labels_ref:
                        labels_ref = labels
                    series_list.append({"name": str(grp), "data": vals})
                return ChartComputedData(categories=labels_ref, series=series_list)
            else:
                # Find measure for this column to get the right aggregation
                agg = AggregationStrategy.SUM
                for m in metadata.measures:
                    if m.column == y_col:
                        agg = m.aggregation
                        break
                labels, vals = _to_period_grouped(df, x_col, y_col, agg, period_freq)
                return ChartComputedData(
                    categories=labels,
                    series=[{"name": y_col.replace("_", " ").title(), "data": vals}],
                )

        # ── Categorical x-axis (bar / stacked_bar) ───────────────────────────
        if x_col and y_col and x_col in df.columns and y_col in df.columns:
            if group_col and group_col in df.columns:
                top_groups = df[group_col].value_counts().head(5).index.tolist()
                top_x = (
                    df.groupby(x_col)[y_col]
                    .apply(lambda s: float(pd.to_numeric(s, errors="coerce").sum()))
                    .sort_values(ascending=False)
                    .head(12)
                    .index.tolist()
                )
                series_list = []
                for grp in top_groups:
                    sub = df[df[group_col] == grp]
                    vals = []
                    for xv in top_x:
                        s = sub[sub[x_col] == xv][y_col]
                        vals.append(round(float(pd.to_numeric(s, errors="coerce").sum()), 2))
                    series_list.append({"name": str(grp), "data": vals})
                return ChartComputedData(
                    categories=[str(v) for v in top_x],
                    series=series_list,
                )
            else:
                grouped = (
                    df.groupby(x_col)[y_col]
                    .apply(lambda s: float(pd.to_numeric(s, errors="coerce").sum()))
                    .sort_values(ascending=False)
                    .head(12)
                )
                return ChartComputedData(
                    categories=[str(k) for k in grouped.index],
                    series=[
                        {
                            "name": y_col.replace("_", " ").title(),
                            "data": [round(float(v), 2) for v in grouped.values],
                        }
                    ],
                )

    except Exception as exc:
        logger.warning("Chart compute failed for %s/%s: %s", x_col, y_col, exc)

    return ChartComputedData()


# ── Forecast ───────────────────────────────────────────────────────────────────

def compute_forecast_data(
    df: pd.DataFrame,
    column: str,
    metadata: SemanticMetadata,
) -> ForecastComputedData:
    """
    Compute the historical time series for a forecast widget.
    forecast/lower/upper arrays are left empty — ForecastWidget fills them
    at render-time via Mamba SSM inference.
    """
    ts = metadata.time_series
    try:
        if ts and ts.date_column in df.columns and column in df.columns:
            freq_map = {"daily": "D", "weekly": "W", "monthly": "M", "quarterly": "Q", "yearly": "Y"}
            period_freq = freq_map.get(ts.frequency.value, "M")
            labels, vals = _to_period_grouped(df, ts.date_column, column, AggregationStrategy.SUM, period_freq)
            return ForecastComputedData(historical=vals, labels=labels)

        if column in df.columns:
            s = pd.to_numeric(df[column], errors="coerce").dropna()
            vals = [round(float(v), 2) for v in s.tolist()]
            labels = [str(i) for i in range(len(vals))]
            return ForecastComputedData(historical=vals, labels=labels)
    except Exception as exc:
        logger.warning("Forecast compute failed for %s: %s", column, exc)

    return ForecastComputedData()


# ── Table ──────────────────────────────────────────────────────────────────────

def compute_table_data(
    df: pd.DataFrame,
    metadata: SemanticMetadata,
    max_rows: int = 20,
) -> TableComputedData:
    """
    Build a summary table: group by the primary dimension, aggregate top KPI measures.
    Falls back to the first N raw rows if no dimension/measure is available.
    """
    if not metadata.dimensions or not metadata.measures:
        rows = df.head(max_rows).fillna("").to_dict(orient="records")
        return TableComputedData(
            rows=[{str(k): str(v) for k, v in r.items()} for r in rows],
            total=len(df),
        )

    dim = metadata.dimensions[0]
    kpi_measures = [m for m in metadata.measures if m.is_kpi_candidate][:3]
    if not kpi_measures:
        kpi_measures = metadata.measures[:3]

    if dim.column not in df.columns:
        rows = df.head(max_rows).fillna("").to_dict(orient="records")
        return TableComputedData(
            rows=[{str(k): str(v) for k, v in r.items()} for r in rows],
            total=len(df),
        )

    try:
        agg_spec = {
            m.column: "sum"
            for m in kpi_measures
            if m.column in df.columns
        }
        if not agg_spec:
            rows = df.head(max_rows).fillna("").to_dict(orient="records")
            return TableComputedData(
                rows=[{str(k): str(v) for k, v in r.items()} for r in rows],
                total=len(df),
            )

        grouped = df.groupby(dim.column).agg(agg_spec).reset_index()
        sort_col = kpi_measures[0].column if kpi_measures[0].column in grouped.columns else None
        if sort_col:
            grouped = grouped.sort_values(sort_col, ascending=False)
        grouped = grouped.head(max_rows)

        rows: list[dict[str, Any]] = []
        for _, row in grouped.iterrows():
            r: dict[str, Any] = {}
            for k, v in row.items():
                if pd.isna(v):
                    r[str(k)] = ""
                elif isinstance(v, (int, float, np.integer, np.floating)):
                    r[str(k)] = round(float(v), 2)
                else:
                    r[str(k)] = str(v)
            rows.append(r)

        return TableComputedData(rows=rows, total=len(grouped))

    except Exception as exc:
        logger.warning("Table compute failed: %s", exc)
        rows_fallback = df.head(max_rows).fillna("").to_dict(orient="records")
        return TableComputedData(
            rows=[{str(k): str(v) for k, v in r.items()} for r in rows_fallback],
            total=len(df),
        )
