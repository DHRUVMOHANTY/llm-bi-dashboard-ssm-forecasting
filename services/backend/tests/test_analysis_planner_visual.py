"""
Phase 27 S6 — tests for Insight-to-Visual Matching.

Proves each evidence shape maps to the chart that proves the conclusion (trend→line,
contribution→bar, concentration→pareto, comparison→ranked bar, forecast→forecast,
variance→variance), every selection is renderable, and the chart is chosen from the
analytical INTENT — not because a dimension happens to exist.

Run: pytest tests/test_analysis_planner_visual.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from analysis_planner import build_analysis_plan, select_chart
from analysis_planner.visual_matching import SAFE_RENDER_TYPES


def _ev(evidence_kind, measure="Revenue", dimension=None, time_based=False):
    return SimpleNamespace(evidence_kind=evidence_kind, measure=measure,
                           dimension=dimension, time_based=time_based)


# ── Per-shape mapping ─────────────────────────────────────────────────────────

class TestChartMapping:
    def test_trend_to_line(self):
        c = select_chart(_ev("trend", time_based=True))
        assert c.chart_type == "line" and c.render_type == "line" and c.time_based

    def test_contribution_to_bar(self):
        c = select_chart(_ev("contribution", dimension="Category"))
        assert c.chart_type == "bar" and c.render_type == "bar" and c.sort == "desc"

    def test_concentration_to_pareto(self):
        c = select_chart(_ev("concentration", dimension="Customer"))
        assert c.chart_type == "pareto"
        assert c.render_type == "bar"           # pareto rendered as a sorted bar
        assert c.sort == "desc" and c.limit

    def test_comparison_to_ranked_bar(self):
        c = select_chart(_ev("comparison", dimension="Product"))
        assert c.chart_type == "ranked_bar"
        assert c.orientation == "horizontal" and c.sort == "desc"

    def test_forecast_to_forecast_chart(self):
        c = select_chart(_ev("forecast"))
        assert c.chart_type == "forecast" and c.render_type == "forecast" and c.time_based

    def test_variance_to_variance_chart(self):
        c = select_chart(_ev("variance", dimension="Region"))
        assert c.chart_type == "variance" and c.render_type == "bar"

    def test_composition_to_stacked_bar(self):
        c = select_chart(_ev("composition", dimension="Category"))
        assert c.chart_type == "stacked_bar" and c.render_type == "stacked_bar"


# ── Render safety ─────────────────────────────────────────────────────────────

class TestRenderSafety:
    def test_every_render_type_is_renderable(self):
        for kind in ("trend", "contribution", "concentration", "comparison",
                     "forecast", "variance", "composition", "unknown_shape"):
            c = select_chart(_ev(kind))
            assert c.render_type in SAFE_RENDER_TYPES

    def test_unknown_shape_safe_default(self):
        c = select_chart(_ev("nonsense"))
        assert c.render_type in SAFE_RENDER_TYPES

    def test_rationale_present(self):
        c = select_chart(_ev("trend"))
        assert len(c.rationale) > 10


# ── Driven by intent, not dimension existence ─────────────────────────────────

class TestIntentDriven:
    def test_trend_stays_line_even_with_dimension(self):
        # A dimension exists, but a trend's intent is temporal → still a line, not a bar.
        c = select_chart(_ev("trend", dimension="Category", time_based=True))
        assert c.chart_type == "line"

    def test_forecast_stays_forecast_with_dimension(self):
        c = select_chart(_ev("forecast", dimension="Category"))
        assert c.chart_type == "forecast"


# ── Plan integration ──────────────────────────────────────────────────────────

def _measure(name, fmt="currency", mtype="additive", agg="SUM"):
    return SimpleNamespace(name=name, format_hint=fmt, metric_type=mtype, aggregation=agg)


def _model():
    return SimpleNamespace(
        name="T",
        all_measures=lambda: [_measure("Revenue"),
                              _measure("Customer Count", fmt="number", agg="COUNT")],
        all_dimensions=lambda: [SimpleNamespace(name="Category", kind="categorical",
                                                cardinality=8, is_high_cardinality=False),
                                SimpleNamespace(name="Country", kind="geographic",
                                                cardinality=20, is_high_cardinality=False)],
        all_time_dimensions=lambda: [SimpleNamespace(name="OrderDate")],
    )


def _bundle():
    return SimpleNamespace(findings=[], insights=[], forecasts={},
                           archetype_id="steady_state", source_name="T")


class TestPlanIntegration:
    def test_all_evidence_has_chart(self):
        plan = build_analysis_plan("revenue growth customer", _bundle(), _model())
        assert plan.required_evidence
        assert all(e.chart_type and e.chart for e in plan.required_evidence)

    def test_trend_evidence_charts_as_line(self):
        plan = build_analysis_plan("revenue", _bundle(), _model())
        trend = [e for e in plan.required_evidence if e.evidence_kind == "trend"]
        assert trend and all(e.chart.render_type == "line" for e in trend)

    def test_distinct_evidence_charts_assigned(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model())
        assert all(e.chart is not None for e in plan.distinct_evidence())

    def test_chart_types_span_multiple_kinds(self):
        # A real investigation produces a variety of charts, not all bars.
        plan = build_analysis_plan("revenue growth forecast", _bundle(), _model())
        kinds = {e.chart_type for e in plan.required_evidence}
        assert "line" in kinds
        assert "forecast" in kinds
        assert len(kinds) >= 3
