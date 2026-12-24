"""
Phase 27 S6 — Insight-to-Visual Matching.

The planner decides the chart, not the renderer and not the presence of a dimension. Each
piece of evidence has an analytical *shape* (its evidence_kind); this module maps that shape
to the chart that proves the conclusion:

    trend         → line
    contribution  → bar (by dimension)
    concentration → pareto (sorted bar, top-N)
    comparison    → ranked bar (sorted, horizontal)
    forecast      → forecast chart (history + projection + band)
    variance      → variance chart (deviation, sorted by magnitude)
    composition   → stacked bar

Because the renderer has no dedicated "pareto" or "variance" type, each selection also carries
a safe `render_type` (line/bar/area/stacked_bar/donut/forecast) plus orientation/sort/limit so
the builder draws the right thing. The chart is chosen from the evidence's INTENT — never
"there is a dimension, so draw a bar." Connector-agnostic; reads only the evidence shape.
"""
from __future__ import annotations

from .models import ChartSelection, EvidenceRequirement

# The renderer's actual capabilities — selections never emit outside this set.
SAFE_RENDER_TYPES = ("line", "bar", "area", "stacked_bar", "donut", "forecast")

# Default top-N caps so concentration / ranked / variance charts stay legible.
_LIMIT_CONCENTRATION = 12
_LIMIT_RANKED = 10
_LIMIT_VARIANCE = 10


def select_chart(evidence) -> ChartSelection:
    """Choose the chart that proves one piece of evidence (duck-typed over EvidenceRequirement).

    Reads `evidence.evidence_kind`, `.dimension`, `.time_based`, `.measure` — the analytical
    intent, not the data's incidental shape.
    """
    kind = getattr(evidence, "evidence_kind", "trend")
    measure = getattr(evidence, "measure", None) or "the metric"
    dimension = getattr(evidence, "dimension", None)

    if kind == "trend":
        return ChartSelection(
            chart_type="line", render_type="line", time_based=True,
            rationale=f"A line chart reveals the {measure} trajectory over time.")

    if kind == "forecast":
        return ChartSelection(
            chart_type="forecast", render_type="forecast", time_based=True,
            rationale=f"A forecast chart projects {measure} forward with a confidence band.")

    if kind == "contribution":
        return ChartSelection(
            chart_type="bar", render_type="bar", sort="desc", limit=_LIMIT_RANKED,
            rationale=(f"A bar chart shows how each {dimension or 'segment'} contributes to {measure}."))

    if kind == "concentration":
        return ChartSelection(
            chart_type="pareto", render_type="bar", sort="desc", limit=_LIMIT_CONCENTRATION,
            rationale=(f"A pareto (sorted bar) exposes how concentrated {measure} is across "
                       f"{dimension or 'contributors'}."))

    if kind == "comparison":
        return ChartSelection(
            chart_type="ranked_bar", render_type="bar", orientation="horizontal",
            sort="desc", limit=_LIMIT_RANKED,
            rationale=(f"A ranked bar surfaces the top and bottom {dimension or 'segments'} by {measure}."))

    if kind == "variance":
        return ChartSelection(
            chart_type="variance", render_type="bar", sort="asc", limit=_LIMIT_VARIANCE,
            rationale=(f"A variance chart isolates the largest deviations in {measure} — "
                       f"worst movers first."))

    if kind == "composition":
        return ChartSelection(
            chart_type="stacked_bar", render_type="stacked_bar",
            rationale=f"A stacked bar shows the {measure} mix across {dimension or 'segments'}.")

    # Unknown shape → an honest, renderable default.
    return ChartSelection(
        chart_type="bar", render_type="bar",
        rationale=f"A bar chart presents {measure}.")


def assign_charts(evidence_list: list[EvidenceRequirement]) -> list[EvidenceRequirement]:
    """Fill `chart_type` + `chart` on each requirement in place; returns the same list."""
    for e in evidence_list:
        sel = select_chart(e)
        e.chart = sel
        e.chart_type = sel.chart_type
    return evidence_list
