"""
Phase 27 S3 — tests for the Evidence Engine.

Proves: every answerable question expands into its full evidence set (primary + supporting),
unanswerable supporting evidence is dropped (never fabricated), each requirement traces to a
question and carries a role, and distinct_evidence() collapses to the actual chart set so
every chart justifies its existence.

Run: pytest tests/test_analysis_planner_evidence.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from analysis_planner import PlanControls, build_analysis_plan


# ── Fakes ─────────────────────────────────────────────────────────────────────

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


def _bundle(findings=None, archetype_id="steady_state"):
    return SimpleNamespace(findings=findings or [], archetype_id=archetype_id,
                           source_name="TestSource", forecasts={})


def _ranking():
    from metric_intelligence.models import MetricProfile, MetricRanking, MetricRole
    return MetricRanking(profiles=[
        MetricProfile(name="Revenue", role=MetricRole.DERIVED_STRATEGIC, tier=1, importance_score=95.0),
        MetricProfile(name="Customer Count", role=MetricRole.COUNT, tier=2, importance_score=66.0),
    ])


# ── Evidence set expansion ────────────────────────────────────────────────────

class TestEvidenceExpansion:
    def test_question_yields_multiple_evidence(self):
        plan = build_analysis_plan("revenue", _bundle(), _model(), ranking=_ranking())
        # the revenue trend question carries supporting evidence (by-segment + forecast)
        ev = plan.evidence_for("q-revenue-trend")
        assert len(ev) >= 2

    def test_primary_evidence_present_and_first(self):
        plan = build_analysis_plan("revenue", _bundle(), _model(), ranking=_ranking())
        ev = plan.evidence_for("q-revenue-trend")
        assert ev[0].role == "primary"
        assert ev[0].evidence_kind == "trend"
        assert sum(1 for e in ev if e.role == "primary") == 1

    def test_supporting_evidence_tagged(self):
        plan = build_analysis_plan("revenue", _bundle(), _model(), ranking=_ranking())
        ev = plan.evidence_for("q-revenue-trend")
        assert any(e.role == "supporting" for e in ev)

    def test_customer_growth_full_evidence_set(self):
        # The canonical spec example: "Is customer growth slowing?" →
        # customer trend + regional contribution + acquisition concentration + forecast.
        plan = build_analysis_plan(
            "is customer growth slowing", _bundle(), _model(), ranking=_ranking(),
            controls=PlanControls(emphasis_themes=["customer"]),
        )
        ev = plan.evidence_for("q-customer-growth")
        kinds = {e.evidence_kind for e in ev}
        assert "trend" in kinds            # customer trend (primary)
        assert "contribution" in kinds     # regional contribution
        assert "concentration" in kinds    # acquisition concentration
        assert "forecast" in kinds         # forecast trend
        # the regional contribution must bind the geographic dimension
        regional = next(e for e in ev if e.evidence_kind == "contribution")
        assert regional.dimension == "Country"


# ── Answerability filtering of supporting evidence ────────────────────────────

class TestSupportingAnswerability:
    def test_supporting_forecast_dropped_without_time(self):
        # No time spine → the revenue trend question itself is unanswerable, so use a model
        # with time but no geographic dim to drop the customer regional-contribution support.
        model = _model(dims=[_dim("Category")])  # categorical only, no geo
        plan = build_analysis_plan(
            "is customer growth slowing", _bundle(), model, ranking=_ranking(),
            controls=PlanControls(emphasis_themes=["customer"]),
        )
        ev = plan.evidence_for("q-customer-growth")
        # regional contribution needs +geo → must be dropped
        assert all(not (e.evidence_kind == "contribution") for e in ev)
        # but the concentration (+dim) and forecast (forecastable) survive
        kinds = {e.evidence_kind for e in ev}
        assert "concentration" in kinds and "forecast" in kinds

    def test_no_unanswerable_evidence_emitted(self):
        model = _model(dims=[])  # no dims at all
        plan = build_analysis_plan("revenue", _bundle(), model, ranking=_ranking())
        # every emitted requirement must be individually answerable (no +dim with no dims)
        assert all(e.dimension is None for e in plan.required_evidence)

    def test_every_evidence_traces_to_answerable_question(self):
        plan = build_analysis_plan("revenue growth customer", _bundle(), _model(), ranking=_ranking())
        ans_ids = {q.id for q in plan.answerable_questions()}
        assert all(e.question_id in ans_ids for e in plan.required_evidence)


# ── distinct_evidence (the chart set) ─────────────────────────────────────────

class TestDistinctEvidence:
    def test_distinct_evidence_dedups_by_signature(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model(), ranking=_ranking())
        distinct = plan.distinct_evidence()
        sigs = [e.signature() for e in distinct]
        assert len(sigs) == len(set(sigs))    # no duplicate charts

    def test_distinct_is_subset_of_required(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model(), ranking=_ranking())
        distinct_ids = {e.id for e in plan.distinct_evidence()}
        all_ids = {e.id for e in plan.required_evidence}
        assert distinct_ids <= all_ids

    def test_distinct_collapses_shared_revenue_trend(self):
        # Revenue trend answers both the revenue-trend and growth-accel questions; the chart
        # set should contain it once.
        plan = build_analysis_plan("revenue growth", _bundle(), _model(), ranking=_ranking())
        trend_revenue = [e for e in plan.distinct_evidence()
                         if e.evidence_kind == "trend" and e.measure == "Revenue"
                         and e.dimension is None]
        assert len(trend_revenue) == 1

    def test_distinct_fewer_than_required_when_overlap(self):
        plan = build_analysis_plan("revenue growth forecast", _bundle(), _model(), ranking=_ranking())
        assert len(plan.distinct_evidence()) < len(plan.required_evidence)


# ── Evidence binding correctness ──────────────────────────────────────────────

class TestEvidenceBinding:
    def test_trend_evidence_time_based_no_dim(self):
        plan = build_analysis_plan("revenue", _bundle(), _model(), ranking=_ranking())
        ev = plan.evidence_for("q-revenue-trend")[0]
        assert ev.time_based is True and ev.dimension is None

    def test_forecast_supporting_time_based(self):
        plan = build_analysis_plan("revenue", _bundle(), _model(), ranking=_ranking())
        fc = [e for e in plan.evidence_for("q-revenue-trend") if e.evidence_kind == "forecast"]
        assert fc and fc[0].time_based is True

    def test_chart_type_assigned_by_s6(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model(), ranking=_ranking())
        assert all(e.chart_type is not None and e.chart is not None for e in plan.required_evidence)

    def test_evidence_ids_unique(self):
        plan = build_analysis_plan("revenue growth customer forecast", _bundle(), _model(), ranking=_ranking())
        ids = [e.id for e in plan.required_evidence]
        assert len(ids) == len(set(ids))
