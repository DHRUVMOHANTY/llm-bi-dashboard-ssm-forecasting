"""
Recommends chart types based on column data relationships.
Rules: datatype combinations + cardinality + temporal structure.
"""

from __future__ import annotations
from typing import Any

import pandas as pd

from semantic_parser.models import (
    ChartType,
    ColumnCorrelation,
    DimensionColumn,
    MeasureColumn,
    TimeSeriesProfile,
    VizRecommendation,
)


def _correlation_pairs(
    df: pd.DataFrame,
    measures: list[MeasureColumn],
) -> list[ColumnCorrelation]:
    """Compute pairwise Pearson correlation for all measure columns."""
    cols = [m.column for m in measures if m.column in df.columns]
    if len(cols) < 2:
        return []

    try:
        corr_matrix = df[cols].dropna().corr()
    except Exception:
        return []

    results: list[ColumnCorrelation] = []
    seen: set[frozenset[str]] = set()

    for i, ca in enumerate(cols):
        for j, cb in enumerate(cols):
            if i >= j:
                continue
            key = frozenset({ca, cb})
            if key in seen:
                continue
            seen.add(key)
            try:
                r = float(corr_matrix.loc[ca, cb])
            except Exception:
                continue
            if abs(r) < 0.3:
                continue
            strength = "strong" if abs(r) >= 0.7 else ("moderate" if abs(r) >= 0.4 else "weak")
            results.append(ColumnCorrelation(
                column_a=ca,
                column_b=cb,
                pearson_r=round(r, 4),
                strength=strength,
            ))

    results.sort(key=lambda c: abs(c.pearson_r), reverse=True)
    return results


def recommend_visualizations(
    df: pd.DataFrame,
    measures: list[MeasureColumn],
    dimensions: list[DimensionColumn],
    ts_profile: TimeSeriesProfile | None,
    columns_metadata: list[dict[str, Any]],
) -> list[VizRecommendation]:
    recs: list[VizRecommendation] = []
    priority = 1

    top_measures = [m for m in measures if m.is_kpi_candidate][:4]
    top_dims = [d for d in dimensions if d.confidence >= 0.3][:3]

    # ── Rule 1: temporal + top measure → line chart ────────────────────────────
    if ts_profile and top_measures:
        best_measure = top_measures[0]
        recs.append(VizRecommendation(
            chart_type=ChartType.LINE,
            x_column=ts_profile.date_column,
            y_column=best_measure.column,
            group_by=None,
            confidence=0.95,
            reason=f"temporal x-axis + primary measure → trend line",
            priority=priority,
        ))
        priority += 1

        # Multiple measures over time → multi-line / area
        if len(top_measures) >= 2:
            recs.append(VizRecommendation(
                chart_type=ChartType.AREA,
                x_column=ts_profile.date_column,
                y_column=top_measures[1].column,
                group_by=None,
                confidence=0.80,
                reason="second measure over time → area chart",
                priority=priority,
            ))
            priority += 1

    # ── Rule 2: low-cardinality dimension + measure → bar chart ───────────────
    low_card_dims = [d for d in top_dims if d.cardinality_class == "low"]
    if low_card_dims and top_measures:
        dim = low_card_dims[0]
        measure = top_measures[0]
        recs.append(VizRecommendation(
            chart_type=ChartType.BAR,
            x_column=dim.column,
            y_column=measure.column,
            group_by=None,
            confidence=0.90,
            reason=f"low-cardinality dimension ({dim.cardinality} values) + measure → bar chart",
            priority=priority,
        ))
        priority += 1

        # Second dimension → grouped / stacked bar
        if len(low_card_dims) >= 2 and len(top_measures) >= 2:
            recs.append(VizRecommendation(
                chart_type=ChartType.STACKED_BAR,
                x_column=low_card_dims[0].column,
                y_column=top_measures[0].column,
                group_by=low_card_dims[1].column if len(low_card_dims) > 1 else None,
                confidence=0.75,
                reason="two dimensions + measure → stacked bar",
                priority=priority,
            ))
            priority += 1

    # ── Rule 3: 2-6 value dimension + measure → donut ─────────────────────────
    donut_dims = [d for d in top_dims if 2 <= d.cardinality <= 6]
    if donut_dims and top_measures:
        recs.append(VizRecommendation(
            chart_type=ChartType.DONUT,
            x_column=None,
            y_column=top_measures[0].column,
            group_by=donut_dims[0].column,
            confidence=0.85,
            reason=f"few-value dimension ({donut_dims[0].cardinality} values) + measure → donut",
            priority=priority,
        ))
        priority += 1

    # ── Rule 4: high-cardinality dimension + measure → treemap ────────────────
    high_card_dims = [d for d in top_dims if d.cardinality_class == "high"]
    if high_card_dims and top_measures:
        recs.append(VizRecommendation(
            chart_type=ChartType.TREEMAP,
            x_column=None,
            y_column=top_measures[0].column,
            group_by=high_card_dims[0].column,
            confidence=0.80,
            reason=f"high-cardinality dimension ({high_card_dims[0].cardinality} values) → treemap",
            priority=priority,
        ))
        priority += 1

    # ── Rule 5: 2 numeric measures → scatter ──────────────────────────────────
    if len(top_measures) >= 2:
        recs.append(VizRecommendation(
            chart_type=ChartType.SCATTER,
            x_column=top_measures[0].column,
            y_column=top_measures[1].column,
            group_by=low_card_dims[0].column if low_card_dims else None,
            confidence=0.70,
            reason="two numeric measures → scatter to show correlation",
            priority=priority,
        ))
        priority += 1

    # ── Rule 6: temporal + dimension + measure → heatmap ──────────────────────
    if ts_profile and low_card_dims and top_measures:
        recs.append(VizRecommendation(
            chart_type=ChartType.HEATMAP,
            x_column=ts_profile.date_column,
            y_column=low_card_dims[0].column,
            group_by=top_measures[0].column,
            confidence=0.65,
            reason="time × dimension × measure → heatmap for density view",
            priority=priority,
        ))
        priority += 1

    return sorted(recs, key=lambda r: r.priority)
