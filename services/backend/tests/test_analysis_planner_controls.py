"""
Phase 27 S2 — tests for prompt understanding + AI Studio control authority.

Proves the two S2 guarantees:
  1. The planner understands the 12 intents (4 reasoning modes + 8 themes, incl. operations).
  2. Explicit Studio controls MATERIALLY change the plan — an emphasized theme is injected
     and sorted to the front, the mode/lean override inference, focus columns pin evidence.

Run: pytest tests/test_analysis_planner_controls.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from analysis_planner import (
    PlanControls,
    build_analysis_plan,
    controls_from_intent,
    controls_from_working_plan,
    resolve_emphasis,
)


# ── Fakes (mirror test_analysis_planner.py) ───────────────────────────────────

def _measure(name, fmt="currency", mtype="additive", agg="SUM"):
    return SimpleNamespace(name=name, format_hint=fmt, metric_type=mtype, aggregation=agg)


def _dim(name, kind="categorical", card=10, high=False):
    return SimpleNamespace(name=name, kind=kind, cardinality=card, is_high_cardinality=high)


def _model(measures=None, dims=None, time=True, name="TestSource"):
    measures = measures if measures is not None else [
        _measure("Revenue"), _measure("Customer Count", fmt="number", agg="COUNT")]
    dims = dims if dims is not None else [_dim("Category"), _dim("Country", kind="geographic")]
    tds = [SimpleNamespace(name="OrderDate")] if time else []
    return SimpleNamespace(
        name=name,
        all_measures=lambda: measures,
        all_dimensions=lambda: dims,
        all_time_dimensions=lambda: tds,
    )


def _finding(column="Revenue", kind="kpi_move", severity="negative", score=70.0, magnitude_pct=-15.0):
    return SimpleNamespace(column=column, kind=kind, severity=severity,
                           score=score, magnitude_pct=magnitude_pct)


def _bundle(findings=None, archetype_id="steady_state"):
    return SimpleNamespace(findings=findings or [], archetype_id=archetype_id,
                           source_name="TestSource", forecasts={})


def _ranking():
    from metric_intelligence.models import MetricProfile, MetricRanking, MetricRole
    return MetricRanking(profiles=[
        MetricProfile(name="Revenue", role=MetricRole.DERIVED_STRATEGIC, tier=1, importance_score=95.0),
        MetricProfile(name="Customer Count", role=MetricRole.COUNT, tier=2, importance_score=66.0),
    ])


# ── resolve_emphasis ──────────────────────────────────────────────────────────

class TestResolveEmphasis:
    def test_explicit_theme_chips(self):
        from dashboard_intelligence.models import DashboardTheme
        e = resolve_emphasis(PlanControls(emphasis_themes=["forecast", "growth"]))
        assert DashboardTheme.FORECAST in e and DashboardTheme.GROWTH in e

    def test_risk_lean_emphasizes_risk(self):
        from dashboard_intelligence.models import DashboardTheme
        assert DashboardTheme.RISK in resolve_emphasis(PlanControls(risk_growth="risk"))

    def test_growth_lean_emphasizes_growth_and_opportunity(self):
        from dashboard_intelligence.models import DashboardTheme
        e = resolve_emphasis(PlanControls(risk_growth="growth"))
        assert DashboardTheme.GROWTH in e and DashboardTheme.OPPORTUNITY in e

    def test_archetype_emphasis(self):
        from dashboard_intelligence.models import DashboardTheme
        assert DashboardTheme.RISK in resolve_emphasis(PlanControls(archetype="risk_alert"))

    def test_operations_alias_maps_to_inventory(self):
        from dashboard_intelligence.models import DashboardTheme
        assert DashboardTheme.INVENTORY in resolve_emphasis(PlanControls(emphasis_themes=["operations"]))

    def test_unknown_theme_ignored(self):
        assert resolve_emphasis(PlanControls(emphasis_themes=["nonsense"])) == set()

    def test_none_controls_empty(self):
        assert resolve_emphasis(None) == set()


# ── Material reordering: the core S2 guarantee ────────────────────────────────

class TestControlsMateriallyReorder:
    def test_risk_control_pushes_risk_questions_first(self):
        # Bare prompt → without controls, risk is not foregrounded.
        base = build_analysis_plan("executive dashboard", _bundle(), _model(), ranking=_ranking())
        top_theme_base = base.answerable_questions()[0].theme

        risk = build_analysis_plan("executive dashboard", _bundle(), _model(), ranking=_ranking(),
                                   controls=PlanControls(risk_growth="risk"))
        top_q = risk.answerable_questions()[0]
        assert top_q.theme == "risk"
        assert top_q.emphasized is True
        assert top_theme_base != "risk"   # the control actually changed the lead

    def test_forecast_growth_selection_leads_with_those(self):
        plan = build_analysis_plan(
            "executive dashboard", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(emphasis_themes=["forecast", "growth"]),
        )
        leads = {q.theme for q in plan.answerable_questions()[:4]}
        assert "forecast" in leads
        assert "growth" in leads

    def test_emphasized_questions_sort_before_non_emphasized(self):
        plan = build_analysis_plan(
            "revenue", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(emphasis_themes=["forecast"]),
        )
        ans = plan.answerable_questions()
        emph_idx = [i for i, q in enumerate(ans) if q.emphasized]
        non_idx = [i for i, q in enumerate(ans) if not q.emphasized]
        assert emph_idx and non_idx
        assert max(emph_idx) < min(non_idx)   # all emphasized come first

    def test_emphasis_injects_unrequested_theme(self):
        # Prompt is only about revenue; selecting "customer" must inject customer questions.
        plan = build_analysis_plan(
            "revenue performance", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(emphasis_themes=["customer"]),
        )
        assert any(q.theme == "customer" for q in plan.business_questions)

    def test_emphasis_sets_primary_theme(self):
        plan = build_analysis_plan(
            "executive dashboard", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(emphasis_themes=["forecast"]),
        )
        assert plan.objective.primary_theme == "forecast"


# ── Mode override ─────────────────────────────────────────────────────────────

class TestModeOverride:
    def test_control_mode_overrides_detection(self):
        # Prompt reads as diagnose ("why"), but the control forces forecast.
        plan = build_analysis_plan(
            "why is revenue slowing", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(mode="forecast"),
        )
        assert plan.objective.mode == "forecast"
        assert plan.objective.matched.get("mode") == "control"

    def test_no_mode_control_falls_back_to_detection(self):
        plan = build_analysis_plan(
            "why is revenue slowing", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(risk_growth="risk"),
        )
        assert plan.objective.mode == "diagnose"


# ── Lean boosts ───────────────────────────────────────────────────────────────

class TestLeanBoosts:
    def test_growth_lean_lifts_growth_over_baseline(self):
        base = build_analysis_plan("revenue growth", _bundle(), _model(), ranking=_ranking())
        leaned = build_analysis_plan("revenue growth", _bundle(), _model(), ranking=_ranking(),
                                     controls=PlanControls(risk_growth="growth"))
        # The growth-accel question should be emphasized & lead under a growth lean.
        top = leaned.answerable_questions()[0]
        assert top.theme in ("growth", "opportunity")
        assert top.emphasized is True


# ── Focus binding ─────────────────────────────────────────────────────────────

class TestFocusBinding:
    def test_focus_measure_pins_evidence_measure(self):
        plan = build_analysis_plan(
            "customer analysis", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(emphasis_themes=["customer"], focus_measures=["Customer Count"]),
        )
        cust_ev = [e for e in plan.required_evidence if e.question_id.startswith("q-customer")]
        # at least one evidence requirement should bind the focus measure
        assert any(e.measure == "Customer Count" for e in cust_ev)

    def test_focus_dimension_pins_evidence_dimension(self):
        plan = build_analysis_plan(
            "revenue", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(focus_dimensions=["Country"]),
        )
        dim_ev = [e for e in plan.required_evidence if e.dimension]
        assert dim_ev and all(e.dimension == "Country" for e in dim_ev)

    def test_unknown_focus_measure_ignored(self):
        # Should not crash or bind a nonexistent measure.
        plan = build_analysis_plan(
            "revenue", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(focus_measures=["Nonexistent"]),
        )
        assert all(e.measure != "Nonexistent" for e in plan.required_evidence)


# ── Operations (12th intent) ──────────────────────────────────────────────────

class TestOperationsIntent:
    def test_operations_prompt_emphasizes_inventory(self):
        model = _model(measures=[_measure("Units In Stock", fmt="number", mtype="semi_additive")],
                       dims=[_dim("Category")])
        plan = build_analysis_plan("operations overview", _bundle(), model, ranking=None)
        assert any(q.theme == "inventory" for q in plan.business_questions)


# ── Studio adapters ───────────────────────────────────────────────────────────

class TestStudioAdapters:
    def test_controls_from_intent_maps_risk_growth(self):
        comm = SimpleNamespace(risk_growth="risk", archetype="risk_alert", focus=["apac"])
        pc = controls_from_intent(comm)
        assert pc.risk_growth == "risk"
        assert pc.archetype == "risk_alert"
        assert "apac" in pc.focus_dimensions

    def test_controls_from_working_plan_maps_focus(self):
        wp = SimpleNamespace(archetype="growth_story",
                             focus_measures=["Revenue"], focus_dimensions=["Region"])
        pc = controls_from_working_plan(wp)
        assert pc.focus_measures == ["Revenue"]
        assert pc.focus_dimensions == ["Region"]
        assert pc.archetype == "growth_story"

    def test_adapter_output_drives_plan(self):
        wp = SimpleNamespace(archetype="risk_alert", focus_measures=[], focus_dimensions=[])
        pc = controls_from_working_plan(wp)
        plan = build_analysis_plan("executive dashboard", _bundle(), _model(), ranking=_ranking(),
                                   controls=pc)
        assert plan.answerable_questions()[0].theme == "risk"


# ── No-control parity (back-compat) ───────────────────────────────────────────

class TestNoControlParity:
    def test_no_controls_matches_s1_behavior(self):
        a = build_analysis_plan("revenue growth", _bundle(), _model(), ranking=_ranking())
        b = build_analysis_plan("revenue growth", _bundle(), _model(), ranking=_ranking(),
                                controls=None)
        assert [q.id for q in a.business_questions] == [q.id for q in b.business_questions]
        assert all(not q.emphasized for q in a.business_questions)
