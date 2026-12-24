"""
Converts SemanticMetadata into compressed context strings for prompt injection.

Key principle: never dump raw CSV rows into prompts.
Instead, produce dense one-line summaries that maximise information per token.

Example output for a measure column:
  "Revenue_INR: avg=7.1M, SUM, currency, grew +40% H2, rank=1 KPI"

Example output for a dimension:
  "Region: 5 values (North, South, East, West, Central), geographic, filter-ready"
"""

from __future__ import annotations

from semantic_parser.models import SemanticMetadata
from prompt_builder.token_utils import compress_list, format_number


# ── Measure context ──────────��─────────────────────────────────────────────────

def _measure_line(m) -> str:
    parts = [f"{m.column}"]
    parts.append(f"agg={m.aggregation.value}")
    parts.append(f"fmt={m.format_hint.value}")
    if m.variance_score > 0.1:
        parts.append(f"variance={m.variance_score:.2f}")
    if m.is_kpi_candidate:
        parts.append(f"KPI-rank={m.kpi_rank}")
    return ", ".join(parts)


def build_measures_context(metadata: SemanticMetadata, max_measures: int = 5) -> str:
    if not metadata.measures:
        return "No numeric measures detected."
    lines = [_measure_line(m) for m in metadata.measures[:max_measures]]
    return "\n".join(f"  - {l}" for l in lines)


# ── Dimension context ──────���───────────────────────────────────────────────────

def _dimension_line(d) -> str:
    top = compress_list(d.top_values, max_items=4)
    geo = " [geographic]" if d.is_geographic else ""
    return f"{d.column}: {d.cardinality} values ({top}){geo}"


def build_dimensions_context(metadata: SemanticMetadata, max_dims: int = 4) -> str:
    if not metadata.dimensions:
        return "No categorical dimensions detected."
    lines = [_dimension_line(d) for d in metadata.dimensions[:max_dims]]
    return "\n".join(f"  - {l}" for l in lines)


# ── Time-series context ──────────��─────────────────────────────────────────────

def build_time_series_context(metadata: SemanticMetadata) -> str:
    ts = metadata.time_series
    if ts is None:
        return "No time-series column detected."
    seasonal = f", seasonal (strength={ts.seasonality_strength:.2f})" if ts.seasonal else ""
    gaps = f", {ts.gap_count} gaps" if ts.has_gaps else ""
    forecast = "forecast-ready" if ts.is_forecast_ready else "insufficient for forecasting"
    return (
        f"{ts.date_column}: {ts.frequency.value} data, "
        f"{ts.record_count} records, {ts.date_range_days}d range{seasonal}{gaps}, {forecast}"
    )


# ── KPI summary ────��──────────────────────────────���───────────────────────────

def build_kpi_context(metadata: SemanticMetadata) -> str:
    if not metadata.kpi_candidates:
        return "No KPI candidates identified."
    kpis = metadata.kpi_candidates[:4]
    return f"Top KPIs (ranked): {', '.join(kpis)}"


# ── Forecast context ────────────────────────────��─────────────────────────────

def build_forecast_context(metadata: SemanticMetadata) -> str:
    if not metadata.forecast_candidates:
        return "No forecast candidates identified."
    lines = [
        f"{fc.column} ({fc.suggested_horizon}-step horizon, conf={fc.confidence:.2f})"
        for fc in metadata.forecast_candidates[:3]
    ]
    return ", ".join(lines)


# ── Narrative signals context ───��─────────────────────────────────────────────

def build_narrative_context(
    metadata: SemanticMetadata,
    max_signals: int = 4,
    offset: int = 0,
) -> str:
    if not metadata.narrative_signals:
        return "No significant narrative signals detected."
    window = metadata.narrative_signals[offset : offset + max_signals]
    if not window:
        window = metadata.narrative_signals[:max_signals]
    lines = [s.description for s in window]
    return "\n".join(f"  - {l}" for l in lines)


# ── Viz recommendations context ────��──────────────────────────────────────────

def build_viz_context(metadata: SemanticMetadata, max_recs: int = 4) -> str:
    if not metadata.viz_recommendations:
        return "No chart recommendations available."
    lines = [
        f"{r.chart_type.value} ({r.x_column or '-'} × {r.y_column or '-'}, group={r.group_by})"
        for r in metadata.viz_recommendations[:max_recs]
    ]
    return ", ".join(lines)


# ── Full compressed context block ─────���───────────────────────────────────────

def build_full_context(
    metadata: SemanticMetadata,
    max_input_tokens: int = 600,
) -> str:
    """
    Assembles all context sections into a single compressed string.
    Respects max_input_tokens budget by progressively truncating sections.
    """
    industry = metadata.industry_hint or "business"
    rows = metadata.row_count
    cols = metadata.column_count

    sections = [
        f"Dataset: {rows} rows, {cols} columns, industry={industry}",
        f"KPIs: {build_kpi_context(metadata)}",
        f"Measures:\n{build_measures_context(metadata)}",
        f"Dimensions:\n{build_dimensions_context(metadata)}",
        f"Time-series: {build_time_series_context(metadata)}",
        f"Forecast candidates: {build_forecast_context(metadata)}",
        f"Chart recommendations: {build_viz_context(metadata)}",
        f"Key signals:\n{build_narrative_context(metadata)}",
    ]

    # Join and truncate to budget
    char_budget = max_input_tokens * 4  # chars-per-token approximation
    result = "\n".join(sections)
    if len(result) <= char_budget:
        return result

    # Progressive truncation: drop lower-priority sections until it fits
    for cutoff in range(len(sections) - 1, 2, -1):
        result = "\n".join(sections[:cutoff])
        if len(result) <= char_budget:
            return result

    return "\n".join(sections[:3])
