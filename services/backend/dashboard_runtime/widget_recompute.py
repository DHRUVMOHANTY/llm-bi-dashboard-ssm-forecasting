"""
Widget recompute — rebuilds each data-bound widget's computedData from a filtered df.

Widgets ship PRE-AGGREGATED data (computed once at generation from the full dataset),
so interactive filtering cannot slice the aggregates client-side — it must recompute
from the raw rows. This reuses the same compute_* helpers as generation, so a filtered
value is identical to what generation would have produced for that subset.

Column semantics don't change when rows are filtered, so the full-dataset `metadata`
(aggregations, time-series profile) is reused as-is. Forecast widgets recompute their
historical series from the filtered subset (the frontend then re-runs Mamba SSM on it);
insight widgets are handled separately by narrative_runtime.
"""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from semantic_parser.models import ChartType, SemanticMetadata, VizRecommendation
from schema_assembler.data_computer import (
    compute_chart_data,
    compute_forecast_data,
    compute_kpi_data,
    compute_table_data,
)

logger = logging.getLogger(__name__)


def _viz_from_widget(widget: dict[str, Any]) -> VizRecommendation | None:
    """Reconstruct a VizRecommendation from a chart widget's stored axes."""
    try:
        return VizRecommendation(
            chart_type=ChartType(widget["chartType"]),
            x_column=widget.get("xAxis"),
            y_column=widget.get("yAxis"),
            group_by=widget.get("groupBy"),
            confidence=1.0,
            reason="filtered recompute",
            priority=1,
        )
    except Exception as exc:
        logger.warning("Could not rebuild viz for %s: %s", widget.get("id"), exc)
        return None


def recompute_widgets(
    df: pd.DataFrame,
    metadata: SemanticMetadata,
    widgets: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Recompute computedData for every data-bound widget. Returns { widgetId: data }."""
    measure_by_col = {m.column: m for m in metadata.measures}
    out: dict[str, dict[str, Any]] = {}

    for w in widgets:
        wtype = w.get("type")
        wid = w.get("id")
        if not wid:
            continue

        try:
            if wtype == "kpi":
                measure = measure_by_col.get(w.get("metric"))
                if measure is not None:
                    out[wid] = compute_kpi_data(df, measure, metadata).to_dict()

            elif wtype == "chart":
                viz = _viz_from_widget(w)
                if viz is not None:
                    out[wid] = compute_chart_data(
                        df, viz, metadata, override_chart_type=ChartType(w["chartType"])
                    ).to_dict()

            elif wtype == "table":
                out[wid] = compute_table_data(df, metadata, max_rows=20).to_dict()

            elif wtype == "forecast":
                # Recompute the historical series from the filtered subset; the
                # frontend ForecastWidget re-runs Mamba SSM on the new series.
                col = w.get("metric")
                if col:
                    out[wid] = compute_forecast_data(df, col, metadata).to_dict()
            # insight: left to narrative_runtime

        except Exception as exc:
            logger.warning("Recompute failed for widget %s: %s", wid, exc)

    return out
