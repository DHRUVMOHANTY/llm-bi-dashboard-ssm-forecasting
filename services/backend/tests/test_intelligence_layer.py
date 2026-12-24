"""
Phase 28 — tests for the Intelligence Integration Layer.

Proves the layer assembles ONE bundle + ONE plan from shared inputs (no per-artifact
re-analysis) and that the dashboard projection surfaces the executive insights,
evidence-backed recommendations, forecast narrative, objective, and requested-but-
unavailable themes.

Run: pytest tests/test_intelligence_layer.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from intelligence_layer import (
    assemble_intelligence,
    dashboard_intelligence_block,
)


# ── Fakes ─────────────────────────────────────────────────────────────────────

def _measure(name, fmt="currency", mtype="additive", agg="SUM"):
    return SimpleNamespace(name=name, format_hint=fmt, metric_type=mtype, aggregation=agg)


def _model():
    return SimpleNamespace(
        name="Northwind",
        all_measures=lambda: [_measure("Revenue"),
                              _measure("Customer Count", fmt="number", agg="COUNT")],
        all_dimensions=lambda: [SimpleNamespace(name="Category", kind="categorical",
                                                cardinality=8, is_high_cardinality=False),
                                SimpleNamespace(name="Country", kind="geographic",
                                                cardinality=20, is_high_cardinality=False)],
        all_time_dimensions=lambda: [SimpleNamespace(name="OrderDate")],
        entities=[SimpleNamespace(name="Order")],
    )


def _ranking():
    from metric_intelligence.models import MetricProfile, MetricRanking, MetricRole
    return MetricRanking(profiles=[
        MetricProfile(name="Revenue", role=MetricRole.DERIVED_STRATEGIC, tier=1, importance_score=95.0),
        MetricProfile(name="Customer Count", role=MetricRole.COUNT, tier=2, importance_score=66.0),
    ])


def _finding(column="Revenue", severity="positive", score=85.0, magnitude_pct=30.0, kind="kpi_move"):
    return SimpleNamespace(column=column, kind=kind, severity=severity, score=score,
                           magnitude_pct=magnitude_pct)


def _fb(findings=None, archetype="growth_story"):
    return SimpleNamespace(findings=findings if findings is not None else [_finding()],
                           archetype=archetype, polarity=None, source_name="Northwind")


def _intent(themes=("revenue", "inventory"), prompt_driven=True):
    from dashboard_intelligence.models import DashboardTheme
    return SimpleNamespace(
        themes=[DashboardTheme(t) for t in themes],
        prompt_driven=prompt_driven, archetype=None)


# ── assemble_intelligence ─────────────────────────────────────────────────────

class TestAssemble:
    def test_returns_plan_and_bundle(self):
        intel = assemble_intelligence(_model(), object(), _fb(), _ranking(), {}, prompt="revenue")
        assert intel.plan is not None
        assert intel.bundle is not None

    def test_single_bundle_archetype_from_findings(self):
        intel = assemble_intelligence(_model(), object(), _fb(archetype="growth_story"),
                                      _ranking(), {})
        assert intel.bundle.archetype_id == "growth_story"

    def test_controls_archetype_overrides(self):
        from analysis_planner import PlanControls
        controls = PlanControls(archetype="risk_alert")
        intel = assemble_intelligence(_model(), object(), _fb(archetype="growth_story"),
                                      _ranking(), {}, controls=controls)
        assert intel.bundle.archetype_id == "risk_alert"

    def test_plan_reads_prompt(self):
        intel = assemble_intelligence(_model(), object(), _fb(), _ranking(), {},
                                      prompt="why is revenue slowing")
        assert intel.plan.objective.mode == "diagnose"

    def test_bundle_insights_feed_plan_recommendations(self):
        intel = assemble_intelligence(_model(), object(), _fb(), _ranking(), {}, prompt="revenue")
        # plan recommendations derive from the SAME bundle insights (no re-analysis)
        assert len(intel.plan.recommendations) == len(intel.bundle.insights)

    def test_forecasts_passed_through(self):
        fcs = {"Revenue": SimpleNamespace(quality_label="high", projected_growth_pct=12.0,
                                          horizon=12, grain="month", renderable=True,
                                          scenario_best=1_300_000.0, scenario_worst=900_000.0,
                                          measure="Revenue")}
        intel = assemble_intelligence(_model(), object(), _fb(), _ranking(), fcs, prompt="forecast")
        assert intel.forecasts is fcs
        assert "Revenue" in intel.bundle.forecasts   # same forecast carried onto the bundle


# ── dashboard_intelligence_block ──────────────────────────────────────────────

class TestDashboardBlock:
    def _intel(self, prompt="revenue", fb=None):
        return assemble_intelligence(_model(), object(), fb or _fb(), _ranking(), {}, prompt=prompt)

    def test_block_has_executive_insights(self):
        intel = self._intel()
        block = dashboard_intelligence_block(intel.plan, intel.bundle, _intent())
        assert block["executiveInsights"]
        assert "metric" in block["executiveInsights"][0]

    def test_block_has_recommendations(self):
        intel = self._intel()
        block = dashboard_intelligence_block(intel.plan, intel.bundle, _intent())
        assert block["recommendations"]
        assert "action" in block["recommendations"][0]

    def test_block_has_analysis_objective(self):
        intel = self._intel(prompt="why is revenue slowing")
        block = dashboard_intelligence_block(intel.plan, intel.bundle, _intent())
        assert block["analysis"]["objective"]
        assert block["analysis"]["mode"] == "diagnose"

    def test_block_archetype_matches_bundle(self):
        intel = self._intel(fb=_fb(archetype="growth_story"))
        block = dashboard_intelligence_block(intel.plan, intel.bundle, _intent())
        assert block["archetype"] == "growth_story"

    def test_forecast_narrative_present_when_forecasts(self):
        fcs = {"Revenue": SimpleNamespace(quality_label="high", projected_growth_pct=12.0,
                                          horizon=12, grain="month", renderable=True,
                                          scenario_best=1_300_000.0, scenario_worst=900_000.0,
                                          measure="Revenue")}
        intel = assemble_intelligence(_model(), object(), _fb(), _ranking(), fcs, prompt="forecast")
        block = dashboard_intelligence_block(intel.plan, intel.bundle, _intent())
        assert "forecastNarrative" in block
        assert block["forecastNarrative"]["metric"] == "Revenue"
        assert block["forecastNarrative"]["baseCase"]

    def test_unavailable_lists_requested_unanswerable_theme(self):
        # A model with NO time spine → forecast/trend themes can't be answered.
        m = _model()
        m.all_time_dimensions = lambda: []
        intel = assemble_intelligence(m, object(), _fb(), _ranking(), {}, prompt="revenue forecast")
        from dashboard_intelligence.models import DashboardTheme
        intent = SimpleNamespace(themes=[DashboardTheme("forecast")], prompt_driven=True, archetype=None)
        block = dashboard_intelligence_block(intel.plan, intel.bundle, intent)
        themes_flagged = {u["theme"] for u in block["unavailable"]}
        assert "forecast" in themes_flagged
        assert "unavailable" in block["unavailable"][0]["message"].lower()

    def test_unavailable_empty_when_not_prompt_driven(self):
        intel = self._intel()
        block = dashboard_intelligence_block(intel.plan, intel.bundle,
                                             SimpleNamespace(themes=[], prompt_driven=False, archetype=None))
        assert block["unavailable"] == []

    def test_none_plan_none_bundle_safe(self):
        block = dashboard_intelligence_block(None, None, None)
        assert block == {}


# ── Phase 28 S6/P6 — theme answerability gates ────────────────────────────────

class TestThemeAnswerability:
    """Profitability/inventory must be honestly unavailable when the data lacks the fields."""

    def _model_with(self, measure_names):
        return SimpleNamespace(
            name="T",
            all_measures=lambda: [_measure(n, fmt="number") for n in measure_names],
            all_dimensions=lambda: [SimpleNamespace(name="Category", kind="categorical",
                                                    cardinality=8, is_high_cardinality=False)],
            all_time_dimensions=lambda: [SimpleNamespace(name="OrderDate")],
            entities=[SimpleNamespace(name="Order")],
        )

    def test_profitability_unavailable_without_cost(self):
        from analysis_planner.planner import _theme_supported
        from dashboard_intelligence.models import DashboardTheme
        m = self._model_with(["Revenue", "Average Value per Unit"])  # ratio is NOT profitability
        assert _theme_supported(DashboardTheme.PROFITABILITY, None, m) is False

    def test_profitability_available_with_margin(self):
        from analysis_planner.planner import _theme_supported
        from dashboard_intelligence.models import DashboardTheme
        m = self._model_with(["Revenue", "Gross Margin"])
        assert _theme_supported(DashboardTheme.PROFITABILITY, None, m) is True

    def test_inventory_available_with_stock(self):
        from analysis_planner.planner import _theme_supported
        from dashboard_intelligence.models import DashboardTheme
        m = self._model_with(["Revenue", "Units In Stock"])
        assert _theme_supported(DashboardTheme.INVENTORY, None, m) is True

    def test_inventory_unavailable_without_stock(self):
        from analysis_planner.planner import _theme_supported
        from dashboard_intelligence.models import DashboardTheme
        m = self._model_with(["Revenue", "Customer Count"])
        assert _theme_supported(DashboardTheme.INVENTORY, None, m) is False

    def test_profitability_flagged_unavailable_in_plan(self):
        from analysis_planner import build_analysis_plan
        m = self._model_with(["Revenue", "Customer Count"])
        plan = build_analysis_plan("product profitability analysis", None, m)
        prof = [q for q in plan.business_questions if q.theme == "profitability"]
        assert prof and all(not q.answerable for q in prof)

    def test_revenue_theme_unaffected(self):
        from analysis_planner.planner import _theme_supported
        from dashboard_intelligence.models import DashboardTheme
        m = self._model_with(["Revenue"])
        assert _theme_supported(DashboardTheme.REVENUE, None, m) is True
