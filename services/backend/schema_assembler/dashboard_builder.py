"""
Builds a DashboardSchema dict deterministically from SemanticMetadata + computed data.

Structure generation is 100% deterministic — no LLM calls here.
Natural-language fields start with fallback values; call slot_dashboard_text()
after transformer inference to upgrade them with generated text.

12-column grid layout rules:
  ┌ Section header (full width, h=1)
  ├ KPI row: 4 cards × 3 wide (or 3 × 4, or 2 × 6), h=3
  ├ Section header
  ├ Chart pair: main 8 + side 4, h=5
  ├ Chart pair: equal 6 + 6 (if 3-4 charts), h=5
  ├ Insight row: up to 3 × 4 wide, h=2
  ├ Table: full width, h=7
  ├ Section header (if forecast)
  └ Forecast: 9 wide + insight: 3 wide, h=6
"""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from semantic_parser.models import ChartType, SemanticMetadata
from semantic_parser.preprocessor import safe_column_slug
from schema_assembler.cognition import CognitionProfile, get_profile
from schema_assembler.data_computer import (
    compute_chart_data,
    compute_forecast_data,
    compute_kpi_data,
    compute_table_data,
)

logger = logging.getLogger(__name__)

# ── Industry → dashboard theme heuristic ──────────────────────────────────────

_INDUSTRY_THEME: dict[str, str] = {
    "energy":      "nvidia_ai",
    "petroleum":   "nvidia_ai",
    "oil":         "nvidia_ai",
    "retail":      "bloomberg_terminal",
    "finance":     "bloomberg_terminal",
    "banking":     "bloomberg_terminal",
    "insurance":   "bloomberg_terminal",
    "tech":        "nvidia_ai",
    "software":    "nvidia_ai",
    "healthcare":  "microsoft_fluent",
    "pharma":      "microsoft_fluent",
    "consulting":  "mckinsey_consulting",
    "startup":     "startup_modern",
    "ecommerce":   "bloomberg_terminal",
}

_SEVERITY_MAP: dict[str, str] = {
    "growth_leader":   "positive",
    "top_performer":   "positive",
    "decline_risk":    "negative",
    "bottom_performer": "negative",
    "outlier_high":    "warning",
    "outlier_low":     "warning",
    "anomaly":         "warning",
    "correlation":     "info",
    "seasonal_peak":   "info",
}


def _theme(industry: str | None, override: str | None) -> str:
    if override:
        return override
    if industry:
        for kw, theme_id in _INDUSTRY_THEME.items():
            if kw in industry.lower():
                return theme_id
    return "bloomberg_terminal"


# ── Filter builder ─────────────────────────────────────────────────────────────

def _build_filters(df: pd.DataFrame, metadata: SemanticMetadata) -> list[dict[str, Any]]:
    filters: list[dict[str, Any]] = []

    ts = metadata.time_series
    if ts and ts.date_column in df.columns:
        try:
            dates = pd.to_datetime(df[ts.date_column], errors="coerce").dropna()
            filters.append({
                "id": "date_filter",
                "type": "date_range",
                "field": ts.date_column,
                "label": "Date Range",
                "value": {
                    "start": str(dates.min().date()),
                    "end":   str(dates.max().date()),
                },
            })
        except Exception:
            pass

    # Numeric range (slider) for the primary measure — investigative drilldown.
    range_measures = [m for m in metadata.measures if m.is_kpi_candidate] or metadata.measures
    if range_measures:
        m0 = range_measures[0]
        if m0.column in df.columns:
            nums = pd.to_numeric(df[m0.column], errors="coerce").dropna()
            if len(nums) > 0 and float(nums.max()) > float(nums.min()):
                filters.append({
                    "id": f"range_{safe_column_slug(m0.column)}",
                    "type": "slider",
                    "field": m0.column,
                    "label": m0.suggested_title,
                    "min": round(float(nums.min()), 2),
                    "max": round(float(nums.max()), 2),
                    "value": None,
                })

    for dim in metadata.dimensions:
        if len(filters) >= 6:   # date + slider + up to 4 categorical filters
            break
        if not dim.is_categorical_filter or dim.cardinality > 30:
            continue
        options = ["All"] + [str(v) for v in dim.top_values[:20]]
        ftype = "dropdown" if dim.cardinality <= 10 else "multiselect"
        filters.append({
            "id": f"filter_{safe_column_slug(dim.column)}",
            "type": ftype,
            "field": dim.column,
            "label": dim.column.replace("_", " ").title(),
            "value": "All" if ftype == "dropdown" else None,
            "options": options,
        })

    return filters


# ── Layout builder ─────────────────────────────────────────────────────────────

class _LayoutBuilder:
    """Tracks the current Y cursor and emits layout entries."""

    def __init__(self) -> None:
        self.current_y: int = 0
        self.entries: list[dict[str, Any]] = []

    def _add(self, wid: str, x: int, y: int, w: int, h: int,
             min_w: int | None = None, min_h: int | None = None) -> None:
        entry: dict[str, Any] = {"widgetId": wid, "x": x, "y": y, "w": w, "h": h}
        if min_w is not None:
            entry["minW"] = min_w
        if min_h is not None:
            entry["minH"] = min_h
        self.entries.append(entry)

    def section_header(self, section_id: str) -> None:
        self._add(f"__section_{section_id}", 0, self.current_y, 12, 1)
        self.current_y += 1

    def kpi_row(self, widget_ids: list[str]) -> None:
        n = len(widget_ids)
        if n == 0:
            return
        w = 12 // n
        for i, wid in enumerate(widget_ids):
            self._add(wid, i * w, self.current_y, w, 3, min_w=2, min_h=2)
        self.current_y += 3

    def kpi_spotlight(self, widget_ids: list[str]) -> None:
        """Hero KPI rendered large (left half, tall) + supporting cards stacked right.

        Executive-snapshot framing: one number dominates, the rest support it.
        """
        n = len(widget_ids)
        if n == 0:
            return
        if n == 1:
            self._add(widget_ids[0], 0, self.current_y, 12, 4, min_w=4, min_h=3)
            self.current_y += 4
            return
        hero_h = 4
        self._add(widget_ids[0], 0, self.current_y, 6, hero_h, min_w=4, min_h=3)
        support = widget_ids[1:3]
        sh = max(2, hero_h // len(support))
        for i, wid in enumerate(support):
            self._add(wid, 6, self.current_y + i * sh, 6, sh, min_w=3, min_h=2)
        self.current_y += hero_h

    def chart_pair_main(self, main_id: str, side_id: str | None) -> None:
        """8-wide main chart + optional 4-wide side chart."""
        if side_id:
            self._add(main_id, 0, self.current_y, 8, 5, min_w=4, min_h=3)
            self._add(side_id, 8, self.current_y, 4, 5, min_w=3, min_h=3)
        else:
            self._add(main_id, 0, self.current_y, 12, 5, min_w=4, min_h=3)
        self.current_y += 5

    def chart_pair_equal(self, left_id: str, right_id: str | None) -> None:
        """Two 6-wide charts side by side (or one full-width if only one)."""
        if right_id:
            self._add(left_id,  0, self.current_y, 6, 5, min_w=3, min_h=3)
            self._add(right_id, 6, self.current_y, 6, 5, min_w=3, min_h=3)
        else:
            self._add(left_id, 0, self.current_y, 12, 5, min_w=4, min_h=3)
        self.current_y += 5

    def insights_row(self, widget_ids: list[str]) -> None:
        # h=3 is the content-aware height for an insight card: a title bar plus a
        # severity badge and up to ~4 lines of body text. h=2 clips 3-line insights
        # at narrow (3-across) width; h=4 reserved dead space below the text.
        n = min(len(widget_ids), 3)
        if n == 0:
            return
        w = 12 // n
        for i in range(n):
            self._add(widget_ids[i], i * w, self.current_y, w, 3, min_w=3, min_h=2)
        self.current_y += 3

    def full_width(self, wid: str, h: int = 7) -> None:
        self._add(wid, 0, self.current_y, 12, h, min_w=6, min_h=4)
        self.current_y += h

    def forecast_row(self, forecast_id: str, side_id: str | None) -> None:
        if side_id:
            self._add(forecast_id, 0, self.current_y, 9, 6, min_w=6, min_h=4)
            self._add(side_id,     9, self.current_y, 3, 6, min_w=3, min_h=3)
        else:
            self._add(forecast_id, 0, self.current_y, 12, 6, min_w=6, min_h=4)
        self.current_y += 6


# ── Main skeleton builder ──────────────────────────────────────────────────────

def build_dashboard_skeleton(
    df: pd.DataFrame,
    metadata: SemanticMetadata,
    dataset_id: str,
    theme: str | None = None,
    verbosity: str = "medium",
    focus_columns: list[str] | None = None,
) -> dict[str, Any]:
    """
    Build a complete DashboardSchema dict with all structural + computed fields set.
    Natural-language fields (title, description, insight texts) are set to
    deterministic fallback values; call slot_dashboard_text() to upgrade them.

    The CognitionProfile (derived from verbosity) governs cognition density:
    KPI count + spotlight, chart count + complexity, insight granularity, table
    drilldown inclusion, forecast detail, and the frontend rendering density token.
    """
    profile: CognitionProfile = get_profile(verbosity)
    industry = metadata.industry_hint or "Business"
    # Detail level is part of the identity: each cognition mode is a distinct
    # artifact, so regenerating at a different level never collides in caches.
    dashboard_id = f"gen-{dataset_id[:8]}-{profile.level}"
    theme_id = _theme(metadata.industry_hint, theme)

    layout = _LayoutBuilder()
    widgets: list[dict[str, Any]] = []
    filters = _build_filters(df, metadata)
    filter_ids = [f["id"] for f in filters]

    has_forecast = bool(
        metadata.forecast_candidates
        and metadata.time_series
        and metadata.time_series.is_forecast_ready
    )

    # ── Sections ───────────────────────────────────────────────────────────────
    sections: list[dict[str, Any]] = [
        {"id": "executive_summary", "title": "Executive Summary",
         "description": "Top-line performance metrics"},
        {"id": "sales_section",     "title": "Analytics",
         "description": "Trend and breakdown analysis"},
    ]
    if has_forecast:
        sections.append({
            "id": "forecast_section",
            "title": "Forecasting",
            "description": "Mamba SSM predictive model",
        })

    # ── KPI widgets ────────────────────────────────────────────────────────────
    # Prompt focus (Communication Studio) pulls matching measures to the front, and
    # promotes a focus measure into the KPI set even if it isn't a default candidate.
    focus_set = [c for c in (focus_columns or []) if c]
    by_col = {m.column: m for m in metadata.measures}
    kpi_candidates = [m for m in metadata.measures if m.is_kpi_candidate] or list(metadata.measures)
    if focus_set:
        focus_measures = [by_col[c] for c in focus_set if c in by_col]
        focus_cols = {m.column for m in focus_measures}
        kpi_measures = focus_measures + [m for m in kpi_candidates if m.column not in focus_cols]
    else:
        kpi_measures = kpi_candidates
    kpi_measures = kpi_measures[:profile.kpi_count]

    kpi_ids: list[str] = []
    layout.section_header("executive_summary")

    for measure in kpi_measures:
        wid = f"kpi_{safe_column_slug(measure.column)}"
        kpi_ids.append(wid)

        computed = compute_kpi_data(df, measure, metadata)
        comparison: dict[str, Any] = {"type": "percentage_change", "previousPeriod": True}
        if computed.changePercent is not None:
            comparison["changePercent"] = computed.changePercent

        widgets.append({
            "id": wid,
            "type": "kpi",
            "section": "executive_summary",
            "title": measure.suggested_title,
            "metric": measure.column,
            "aggregation": measure.aggregation.value,
            "format": measure.format_hint.value,
            "comparison": comparison,
            "computedData": computed.to_dict(),
        })

    if profile.kpi_spotlight:
        layout.kpi_spotlight(kpi_ids)
    else:
        layout.kpi_row(kpi_ids)

    # ── Chart widgets ──────────────────────────────────────────────────────────
    layout.section_header("sales_section")

    # Chart-complexity gate: keep only viz whose type the profile permits, then cap.
    _allowed_viz = [
        v for v in metadata.viz_recommendations
        if v.chart_type.value in profile.allowed_chart_types
    ]
    if not _allowed_viz:
        _allowed_viz = list(metadata.viz_recommendations)
    # Focus-aware ordering: charts touching a focus column lead (stable — ties keep
    # the recommender's priority order).
    if focus_set:
        fset = set(focus_set)
        _allowed_viz = sorted(
            _allowed_viz,
            key=lambda v: 0 if (v.y_column in fset or v.x_column in fset or v.group_by in fset) else 1,
        )
    _planned_viz = _allowed_viz[:profile.chart_count]

    chart_ids: list[str] = []
    for i, viz in enumerate(_planned_viz):
        wid = f"chart_{i}"
        chart_ids.append(wid)
        computed_chart = compute_chart_data(df, viz, metadata)

        # Smooth lines only for line/area
        smooth = viz.chart_type in (ChartType.LINE, ChartType.AREA)

        widget: dict[str, Any] = {
            "id": wid,
            "type": "chart",
            "section": "sales_section",
            "title": _chart_title(viz),
            "chartType": viz.chart_type.value,
            "aggregation": "SUM",
            "filters": filter_ids,
            "style": {"showLegend": True, "smoothLines": smooth},
            "computedData": computed_chart.to_dict(),
        }
        if viz.x_column:
            widget["xAxis"] = viz.x_column
        if viz.y_column:
            widget["yAxis"] = viz.y_column
        if viz.group_by:
            widget["groupBy"] = viz.group_by
        widgets.append(widget)

    # Layout: pair 1 (main 8 + side 4), pair 2 (equal 6+6 if more charts)
    if len(chart_ids) >= 2:
        layout.chart_pair_main(chart_ids[0], chart_ids[1])
    elif len(chart_ids) == 1:
        layout.chart_pair_main(chart_ids[0], None)

    if len(chart_ids) == 4:
        layout.chart_pair_equal(chart_ids[2], chart_ids[3])
    elif len(chart_ids) == 3:
        layout.chart_pair_equal(chart_ids[2], None)

    # ── Insight widgets ────────────────────────────────────────────────────────
    # Insight granularity: minimal surfaces only the strongest signal; detailed
    # drills into many. Rendered in rows of 3.
    insight_ids: list[str] = []
    for i, signal in enumerate(metadata.narrative_signals[:profile.insight_count]):
        wid = f"insight_{i}"
        insight_ids.append(wid)
        severity = _SEVERITY_MAP.get(signal.signal_type.value, "info")
        tags = [signal.column]
        if signal.period:
            tags.append(signal.period)
        widgets.append({
            "id": wid,
            "type": "insight",
            "section": "sales_section",
            "title": signal.signal_type.value.replace("_", " ").title(),
            "text": signal.description,          # LLM expands in slot_dashboard_text()
            "severity": severity,
            "tags": tags,
        })

    for chunk_start in range(0, len(insight_ids), 3):
        layout.insights_row(insight_ids[chunk_start:chunk_start + 3])

    # ── Table widget ────────────────────────────────────────────────────────────
    if profile.include_table and metadata.dimensions and metadata.measures:
        table_computed = compute_table_data(df, metadata, max_rows=20)
        dim = metadata.dimensions[0]
        kpi_cols = [m.column for m in metadata.measures if m.is_kpi_candidate][:3]
        if not kpi_cols:
            kpi_cols = [m.column for m in metadata.measures[:3]]
        table_columns = [dim.column] + kpi_cols

        widgets.append({
            "id": "table_summary",
            "type": "table",
            "section": "sales_section",
            "title": f"Top {dim.column.replace('_', ' ').title()} by Performance",
            "columns": table_columns,
            "sortable": True,
            "pagination": True,
            "pageSize": 10,
            "computedData": table_computed.to_dict(),
        })
        layout.full_width("table_summary", h=7)

    # ── Forecast section ────────────────────────────────────────────────────────
    if has_forecast:
        layout.section_header("forecast_section")
        fc = metadata.forecast_candidates[0]
        forecast_computed = compute_forecast_data(df, fc.column, metadata)
        forecast_days = fc.suggested_horizon * 30  # horizon steps → approx calendar days

        widgets.append({
            "id": "forecast_primary",
            "type": "forecast",
            "section": "forecast_section",
            "title": f"{fc.column.replace('_', ' ').title()} Forecast",
            "model": "mamba_ssm",
            "metric": fc.column,
            "forecastDays": forecast_days,
            "confidenceInterval": profile.forecast_confidence_interval,
            "anomalyDetection": profile.forecast_anomaly_detection,
            "computedData": forecast_computed.to_dict(),
        })

        # Side insight panel for forecast section (use 4th narrative signal if available)
        side_id: str | None = None
        if len(metadata.narrative_signals) > 3:
            side_id = "insight_forecast"
            signal = metadata.narrative_signals[3]
            severity = _SEVERITY_MAP.get(signal.signal_type.value, "info")
            widgets.append({
                "id": side_id,
                "type": "insight",
                "section": "forecast_section",
                "title": signal.signal_type.value.replace("_", " ").title(),
                "text": signal.description,
                "severity": severity,
                "tags": [signal.column],
            })

        layout.forecast_row("forecast_primary", side_id)

    return {
        "dashboardId": dashboard_id,
        "title": f"{industry} Analytics Dashboard",          # overwritten by LLM
        "description": (
            f"AI-generated dashboard from {metadata.row_count}-row {industry} dataset."
        ),                                                    # overwritten by LLM
        "industry": industry,
        "datasetId": dataset_id,
        "theme": {"themeId": theme_id},
        "verbosity": profile.level,
        "density": profile.density,
        "gridRowHeight": profile.grid_row_height,
        "gridMargin": profile.grid_margin,
        "filters": filters,
        "sections": sections,
        "widgets": widgets,
        "layouts": layout.entries,
    }


# ── LLM text slot-in ───────────────────────────────────────────────────────────

def slot_dashboard_text(
    schema: dict[str, Any],
    results: dict[str, str],
    metadata: SemanticMetadata,
) -> None:
    """
    Overwrite natural-language fields in the assembled schema with LLM results.
    Fields whose LLM call failed (empty/missing in results) keep their fallback values.
    Modifies schema in-place.
    """
    # Top-level
    if results.get("dashboard_title"):
        schema["title"] = results["dashboard_title"]
    if results.get("dashboard_description"):
        schema["description"] = results["dashboard_description"]

    # Section titles
    _section_task_map = {
        "section_title_executive_summary": "executive_summary",
        "section_title_sales_section":     "sales_section",
        "section_title_forecast_section":  "forecast_section",
    }
    section_by_id = {s["id"]: s for s in schema.get("sections", [])}
    for task_id, section_id in _section_task_map.items():
        if results.get(task_id) and section_id in section_by_id:
            section_by_id[section_id]["title"] = results[task_id]

    # Insight texts and chart summaries
    widget_by_id = {w["id"]: w for w in schema.get("widgets", [])}

    for i in range(6):
        if results.get(f"insight_{i}") and f"insight_{i}" in widget_by_id:
            widget_by_id[f"insight_{i}"]["text"] = results[f"insight_{i}"]
        if results.get(f"chart_summary_{i}") and f"chart_{i}" in widget_by_id:
            # chart_summary is not a standard schema field, but renderers can use it
            widget_by_id[f"chart_{i}"]["summary"] = results[f"chart_summary_{i}"]

    # Forecast commentary
    if results.get("forecast_commentary") and "forecast_primary" in widget_by_id:
        widget_by_id["forecast_primary"]["summary"] = results["forecast_commentary"]


# ── Internal helpers ───────────────────────────────────────────────────────────

def _chart_title(viz) -> str:
    y = (viz.y_column or "Value").replace("_", " ").title()
    x = (viz.x_column or "Category").replace("_", " ").title()
    ct = viz.chart_type.value.replace("_", " ").title()
    if viz.group_by:
        g = viz.group_by.replace("_", " ").title()
        return f"{y} by {x} and {g}"
    if viz.chart_type in (ChartType.DONUT, ChartType.PIE, ChartType.TREEMAP):
        return f"{y} Distribution"
    return f"{y} {ct}"
