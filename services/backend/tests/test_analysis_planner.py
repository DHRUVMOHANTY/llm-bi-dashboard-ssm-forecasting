"""
Phase 27 S1 — tests for the Analysis Planner.

The planner reads a prompt + an AnalyticsBundle (duck-typed) + a SemanticModel
(duck-typed via SimpleNamespace) and emits an AnalysisPlan. These tests pin:
  - objective mode detection (diagnose / forecast / compare / monitor / explore)
  - question generation from the theme library
  - answerability gating against model capability
  - prioritization (intent + evidence + mode boosts)
  - hypotheses scored against findings (supported / refuted / untested)
  - evidence requirements bound to concrete measures/dimensions
  - investigation paths (primary theme first)
  - autonomous (no-prompt) and no-bundle paths

Run: pytest tests/test_analysis_planner.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from analysis_planner import (
    AnalysisPlan,
    BusinessQuestion,
    build_analysis_plan,
)


# ── Fakes ─────────────────────────────────────────────────────────────────────

def _measure(name, fmt="currency", mtype="additive", agg="SUM"):
    return SimpleNamespace(name=name, format_hint=fmt, metric_type=mtype, aggregation=agg)


def _dim(name, kind="categorical", card=10, high=False):
    return SimpleNamespace(name=name, kind=kind, cardinality=card, is_high_cardinality=high)


def _model(measures=None, dims=None, time=True, name="TestSource"):
    measures = measures if measures is not None else [_measure("Revenue")]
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


def _bundle(findings=None, archetype_id="risk_alert", source_name="TestSource"):
    return SimpleNamespace(findings=findings or [], archetype_id=archetype_id,
                           source_name=source_name, forecasts={})


def _ranking_with_count():
    from metric_intelligence.models import MetricProfile, MetricRanking, MetricRole
    return MetricRanking(profiles=[
        MetricProfile(name="Revenue", role=MetricRole.DERIVED_STRATEGIC, tier=1,
                      importance_score=95.0),
        MetricProfile(name="Customer Count", role=MetricRole.COUNT, tier=2,
                      importance_score=66.0),
    ])


# ── Objective / mode ──────────────────────────────────────────────────────────

class TestObjective:
    def test_diagnose_mode_from_why(self):
        plan = build_analysis_plan("why is revenue slowing?", _bundle(), _model())
        assert plan.objective.mode == "diagnose"
        assert plan.objective.primary_theme == "revenue"

    def test_forecast_mode(self):
        plan = build_analysis_plan("forecast revenue for next year", _bundle(), _model())
        assert plan.objective.mode == "forecast"

    def test_compare_mode(self):
        plan = build_analysis_plan("compare performance across regions", _bundle(), _model())
        assert plan.objective.mode == "compare"

    def test_monitor_mode_for_bare_dashboard(self):
        plan = build_analysis_plan("executive dashboard", _bundle(), _model())
        assert plan.objective.mode == "monitor"

    def test_explore_mode_when_no_prompt(self):
        plan = build_analysis_plan("", _bundle(), _model())
        assert plan.objective.mode == "explore"
        assert plan.prompt_driven is False

    def test_objective_statement_nonempty(self):
        plan = build_analysis_plan("why is revenue slowing?", _bundle(), _model())
        assert len(plan.objective.statement) > 15

    def test_prompt_driven_flag_set(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model())
        assert plan.objective.prompt_driven is True


# ── Question generation ───────────────────────────────────────────────────────

class TestQuestionGeneration:
    def test_customer_prompt_generates_customer_question(self):
        plan = build_analysis_plan(
            "is customer growth slowing", _bundle(),
            _model(measures=[_measure("Revenue"), _measure("Customer Count", fmt="number", agg="COUNT")]),
            ranking=_ranking_with_count(),
        )
        texts = [q.text for q in plan.business_questions]
        assert any("customer growth slowing" in t.lower() for t in texts)

    def test_questions_have_positive_priority(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model())
        assert all(q.priority > 0 for q in plan.business_questions)

    def test_answerable_questions_sorted_first(self):
        plan = build_analysis_plan("revenue growth customer forecast", _bundle(), _model())
        flags = [q.answerable for q in plan.business_questions]
        # once we hit a False, all following must be False (answerable-first ordering)
        assert flags == sorted(flags, reverse=True)

    def test_every_question_has_theme_and_evidence_kind(self):
        plan = build_analysis_plan("revenue", _bundle(), _model())
        for q in plan.business_questions:
            assert q.theme
            assert q.evidence_kind in (
                "trend", "contribution", "concentration", "forecast",
                "comparison", "variance", "composition")


# ── Answerability ─────────────────────────────────────────────────────────────

class TestAnswerability:
    def test_no_time_makes_trend_unanswerable(self):
        plan = build_analysis_plan("revenue", _bundle(), _model(time=False))
        trend_qs = [q for q in plan.business_questions if q.evidence_kind == "trend"]
        assert trend_qs and all(not q.answerable for q in trend_qs)

    def test_no_dimensions_makes_contribution_unanswerable(self):
        plan = build_analysis_plan("revenue", _bundle(), _model(dims=[]))
        contrib = [q for q in plan.business_questions if q.evidence_kind == "contribution"]
        assert contrib and all(not q.answerable for q in contrib)

    def test_geo_question_needs_geographic_dimension(self):
        # Only a categorical dim → the +geo customer question is unanswerable.
        plan = build_analysis_plan(
            "customer value by region", _bundle(),
            _model(measures=[_measure("Revenue"), _measure("Customer Count", fmt="number", agg="COUNT")],
                   dims=[_dim("Category")]),
            ranking=_ranking_with_count(),
        )
        geo_q = [q for q in plan.business_questions if q.id.endswith("by_region")]
        assert geo_q and not geo_q[0].answerable

    def test_forecast_answerable_with_time_and_measure(self):
        plan = build_analysis_plan("forecast", _bundle(), _model())
        fc = [q for q in plan.business_questions if q.evidence_kind == "forecast"]
        assert fc and any(q.answerable for q in fc)

    def test_count_question_unanswerable_without_count_measure(self):
        # No count measure and no ranking → the customer-growth (count+time) question can't answer.
        plan = build_analysis_plan("customer growth", _bundle(), _model())
        cust = [q for q in plan.business_questions if q.id == "q-customer-growth"]
        assert cust and not cust[0].answerable


# ── Prioritization ────────────────────────────────────────────────────────────

class TestPrioritization:
    def test_requested_theme_outranks_default(self):
        plan = build_analysis_plan("forecast outlook", _bundle(findings=[]), _model())
        fc = [q for q in plan.answerable_questions() if q.theme == "forecast"]
        assert fc and fc[0].intent_requested is True

    def test_evidence_boost_lifts_questions_with_findings(self):
        # Use the concentration question (base 70) — it has headroom below the 100 clamp,
        # unlike the trend question which saturates on intent+primary boosts alone.
        strong = _bundle(findings=[_finding("Revenue", score=90.0, magnitude_pct=-25.0)],
                         archetype_id="steady_state")
        weak = _bundle(findings=[], archetype_id="steady_state")
        p_strong = build_analysis_plan("revenue", strong, _model())
        p_weak = build_analysis_plan("revenue", weak, _model())
        s = next(q for q in p_strong.business_questions if q.id == "q-revenue-concentration")
        w = next(q for q in p_weak.business_questions if q.id == "q-revenue-concentration")
        assert s.priority > w.priority

    def test_forecast_mode_boosts_forecast_questions(self):
        plan = build_analysis_plan("forecast revenue", _bundle(findings=[]), _model())
        fc = next(q for q in plan.business_questions if q.evidence_kind == "forecast")
        # mode=forecast adds +12 over the base; ensure it is among the top-priority items
        top = plan.answerable_questions()[0]
        assert fc.priority >= top.priority - 0.01 or fc.priority >= 80

    def test_plan_priority_score_matches_top_answerable(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model())
        assert plan.priority_score == plan.answerable_questions()[0].priority


# ── Hypotheses ────────────────────────────────────────────────────────────────

class TestHypotheses:
    def test_one_hypothesis_per_answerable_question(self):
        plan = build_analysis_plan("revenue", _bundle(), _model())
        ans_ids = {q.id for q in plan.answerable_questions()}
        hyp_qids = {h.question_id for h in plan.hypotheses}
        assert hyp_qids <= ans_ids
        assert len(plan.hypotheses) == len(ans_ids)

    def test_negative_finding_supports_negative_hypothesis(self):
        # Revenue concentration hypothesis is negative-leaning; a negative revenue finding
        # on the revenue theme should mark theme hypotheses supported where direction matches.
        b = _bundle(findings=[_finding("Revenue", severity="negative", score=80.0, magnitude_pct=-20.0)])
        plan = build_analysis_plan("revenue", b, _model())
        # the concentration question's hypothesis is negative-direction
        h = next(h for h in plan.hypotheses if h.question_id == "q-revenue-concentration")
        assert h.status == "supported"
        assert "Revenue" in h.supported_by

    def test_positive_finding_refutes_negative_hypothesis(self):
        b = _bundle(findings=[_finding("Revenue", severity="positive", score=80.0, magnitude_pct=22.0)],
                    archetype_id="growth_story")
        plan = build_analysis_plan("revenue", b, _model())
        h = next(h for h in plan.hypotheses if h.question_id == "q-revenue-concentration")
        assert h.status == "refuted"

    def test_no_findings_leaves_hypotheses_untested(self):
        plan = build_analysis_plan("revenue", _bundle(findings=[]), _model())
        assert all(h.status == "untested" for h in plan.hypotheses)


# ── Evidence requirements ─────────────────────────────────────────────────────

class TestEvidence:
    def test_one_evidence_per_answerable_question(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model())
        ans_ids = {q.id for q in plan.answerable_questions()}
        ev_qids = {e.question_id for e in plan.required_evidence}
        assert ev_qids == ans_ids

    def test_trend_evidence_is_time_based_no_dimension(self):
        plan = build_analysis_plan("revenue", _bundle(), _model())
        ev = next(e for e in plan.required_evidence if e.question_id == "q-revenue-trend")
        assert ev.time_based is True
        assert ev.dimension is None
        assert ev.measure == "Revenue"

    def test_contribution_evidence_binds_dimension(self):
        plan = build_analysis_plan("revenue", _bundle(), _model())
        ev = next(e for e in plan.required_evidence if e.question_id == "q-revenue-by_segment")
        assert ev.dimension == "Category"

    def test_geo_evidence_binds_geographic_dimension(self):
        plan = build_analysis_plan(
            "customer value by region", _bundle(),
            _model(measures=[_measure("Revenue"), _measure("Customer Count", fmt="number", agg="COUNT")],
                   dims=[_dim("Category"), _dim("Country", kind="geographic")]),
            ranking=_ranking_with_count(),
        )
        ev = [e for e in plan.required_evidence if e.question_id == "q-customer-by_region"]
        assert ev and ev[0].dimension == "Country"

    def test_chart_type_assigned(self):
        # Slice 6 fills chart_type on every evidence requirement.
        plan = build_analysis_plan("revenue", _bundle(), _model())
        assert all(e.chart_type is not None for e in plan.required_evidence)


# ── Investigation paths ───────────────────────────────────────────────────────

class TestInvestigationPaths:
    def test_path_per_answerable_theme(self):
        plan = build_analysis_plan("revenue forecast", _bundle(), _model())
        path_themes = {p.theme for p in plan.investigation_paths}
        answerable_themes = {q.theme for q in plan.answerable_questions()}
        assert path_themes == answerable_themes

    def test_primary_theme_path_first(self):
        plan = build_analysis_plan("why is revenue slowing", _bundle(), _model())
        assert plan.investigation_paths[0].theme == plan.objective.primary_theme

    def test_path_steps_populated(self):
        plan = build_analysis_plan("revenue", _bundle(), _model())
        assert all(len(p.steps) >= 1 for p in plan.investigation_paths)


# ── Autonomous / no-bundle ────────────────────────────────────────────────────

class TestAutonomousAndNoBundle:
    def test_no_prompt_still_produces_plan(self):
        plan = build_analysis_plan("", _bundle(findings=[_finding("Revenue")]), _model())
        assert isinstance(plan, AnalysisPlan)
        assert plan.business_questions
        assert plan.priority_score > 0

    def test_no_prompt_data_adds_implicated_themes(self):
        # A strong negative finding should pull RISK into the autonomous investigation.
        b = _bundle(findings=[_finding("Revenue", severity="negative", score=85.0, magnitude_pct=-30.0)])
        plan = build_analysis_plan("", b, _model())
        assert "risk" in {q.theme for q in plan.business_questions}

    def test_no_bundle_forms_plan_from_model(self):
        plan = build_analysis_plan("revenue growth", None, _model())
        assert plan.business_questions
        assert all(h.status == "untested" for h in plan.hypotheses)

    def test_never_empty_for_supported_model(self):
        plan = build_analysis_plan("executive dashboard", _bundle(), _model())
        assert len(plan.answerable_questions()) >= 1


# ── Plan shape / accessors ────────────────────────────────────────────────────

class TestPlanShape:
    def test_plan_has_all_sections(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model())
        assert plan.objective
        assert plan.business_questions
        assert plan.required_evidence
        assert plan.investigation_paths
        assert plan.source_name == "TestSource"

    def test_top_question_is_highest_answerable(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model())
        assert plan.top_question() == plan.answerable_questions()[0]

    def test_evidence_for_filters_by_question(self):
        plan = build_analysis_plan("revenue", _bundle(), _model())
        q = plan.top_question()
        ev = plan.evidence_for(q.id)
        assert all(e.question_id == q.id for e in ev)
