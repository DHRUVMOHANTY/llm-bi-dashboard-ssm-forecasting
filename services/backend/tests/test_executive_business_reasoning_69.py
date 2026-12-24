"""Phase 69 — Executive Business Reasoning Engine.

Uses the real HR Knowledge Pack (via ``narrative_adapter_for(..., force_enabled=True)``, the same
helper every Phase 54B+ adapter test already uses) rather than a hand-rolled fake pack, so these
tests exercise the actual authored ontology/kpi_dependency_graph/executive_objectives — not a
synthetic stand-in that could silently drift from what production packs actually contain.
"""
from __future__ import annotations

import executive_business_reasoning as ebre
from enterprise_knowledge.context.narrative_adapter import narrative_adapter_for
from executive_business_reasoning.models import CausalGraph
from executive_business_reasoning.pattern_detector import classify_shape
from executive_business_reasoning.executive_language import (
    find_banned_phrases, find_unlabeled_percentages,
)

_HR_COLS = ["employee_attrition_rate", "payroll_cost", "employee_engagement_score",
            "headcount", "job_grade", "employee_retention_rate"]


def _hr_adapter():
    return narrative_adapter_for(_HR_COLS, tables=["hr_data"], org="generic", force_enabled=True)


class _Finding:
    def __init__(self, column, kind, severity, magnitude_pct, title="", detail=""):
        self.column, self.kind, self.severity = column, kind, severity
        self.magnitude_pct, self.title, self.detail = magnitude_pct, title, detail


class _Driver:
    def __init__(self, metric, dimension_value, direction, contribution_pct, confidence, explanation):
        self.metric, self.dimension_value, self.direction = metric, dimension_value, direction
        self.contribution_pct, self.confidence, self.explanation = contribution_pct, confidence, explanation


class _Risk:
    def __init__(self, title, metric, severity, confidence, impact, mitigation):
        self.title, self.metric, self.severity = title, metric, severity
        self.confidence, self.impact, self.mitigation = confidence, impact, mitigation


class _Recommendation:
    def __init__(self, title, action, rationale, expected_impact, confidence, impact, metric):
        self.title, self.action, self.rationale = title, action, rationale
        self.expected_impact, self.confidence = expected_impact, confidence
        self.impact, self.metric = impact, metric


class _Bundle:
    findings: list = []
    drivers: list = []
    risks: list = []
    recommendations_v2: list = []
    forecasts: dict = {}


# ── Module 1/2 — objectives + priority hierarchy ────────────────────────────────────────

def test_hr_executive_objectives_are_authored_and_named():
    adapter = _hr_adapter()
    objectives = ebre.reason(_Bundle(), adapter=adapter, metric="payroll_cost", domain="hr").objectives
    names = {o.name for o in objectives}
    assert "Reduce Attrition" in names
    assert "Retain Talent" in names
    assert all(o.source == "authored" for o in objectives)


def test_attrition_rate_is_primary_tier_payroll_is_secondary():
    adapter = _hr_adapter()
    rb_attrition = ebre.reason(_Bundle(), adapter=adapter, metric="employee_attrition_rate", domain="hr")
    rb_payroll = ebre.reason(_Bundle(), adapter=adapter, metric="payroll_cost", domain="hr")
    assert rb_attrition.headline_tier == "primary"
    assert rb_payroll.headline_tier == "secondary"


def test_attrition_matches_reduce_attrition_objective():
    adapter = _hr_adapter()
    rb = ebre.reason(_Bundle(), adapter=adapter, metric="employee_attrition_rate", domain="hr")
    assert rb.primary_objective is not None
    assert rb.primary_objective.name == "Reduce Attrition"


# ── Module 4 — causal graph ──────────────────────────────────────────────────────────────

def test_causal_graph_children_are_the_reverse_of_parents():
    adapter = _hr_adapter()
    rb = ebre.reason(_Bundle(), adapter=adapter, metric="payroll_cost", domain="hr")
    graph: CausalGraph = rb.causal_graph
    assert "headcount" in graph.parents_of("payroll_cost")
    assert "payroll_cost" in graph.children_of("headcount")


# ── Module 3 — cross-KPI reasoning ───────────────────────────────────────────────────────

def test_cross_kpi_detects_compounding_decline():
    class Bundle(_Bundle):
        findings = [
            _Finding("employee_attrition_rate", "kpi_move", "positive", 15.0),
            _Finding("employee_engagement_score", "kpi_move", "negative", -8.0),
        ]

    adapter = _hr_adapter()
    rb = ebre.reason(Bundle(), adapter=adapter, metric="employee_attrition_rate", domain="hr")
    labels = {p.label for p in rb.cross_kpi_patterns}
    assert "compounding_decline" in labels


def test_cross_kpi_empty_when_metric_unauthored():
    adapter = _hr_adapter()
    rb = ebre.reason(_Bundle(), adapter=adapter, metric="totally_unauthored_metric_xyz", domain="hr")
    assert rb.cross_kpi_patterns == []


# ── Module 6 — driver mechanism ──────────────────────────────────────────────────────────

def test_driver_mechanism_cites_authored_parent_with_observed_evidence():
    class Bundle(_Bundle):
        findings = [_Finding("headcount", "kpi_move", "positive", 18.0)]
        drivers = [_Driver("payroll_cost", "IT", "positive", 62.0, 0.8, "IT payroll rose the most")]

    adapter = _hr_adapter()
    rb = ebre.reason(Bundle(), adapter=adapter, metric="payroll_cost", domain="hr")
    assert len(rb.driver_explanations) == 1
    d = rb.driver_explanations[0]
    assert "Headcount" in d.mechanism
    assert any("Headcount" in e for e in d.evidence)


def test_driver_evidence_empty_when_no_parent_movement_observed():
    """Mechanism (the authored relationship) and evidence (observed support for it THIS period)
    are deliberately separate fields — a mechanism can be named even with no fresh evidence."""
    class Bundle(_Bundle):
        drivers = [_Driver("payroll_cost", "IT", "positive", 62.0, 0.8, "IT payroll rose the most")]

    adapter = _hr_adapter()
    rb = ebre.reason(Bundle(), adapter=adapter, metric="payroll_cost", domain="hr")
    d = rb.driver_explanations[0]
    assert d.mechanism != ""
    assert d.evidence == ()


def test_driver_mechanism_empty_when_metric_has_no_causal_graph_coverage():
    class Bundle(_Bundle):
        drivers = [_Driver("employee_satisfaction", None, "positive", 40.0, 0.6, "satisfaction rose")]

    adapter = _hr_adapter()
    rb = ebre.reason(Bundle(), adapter=adapter, metric="employee_satisfaction", domain="hr")
    d = rb.driver_explanations[0]
    assert d.mechanism == ""
    assert d.evidence == ()


# ── Module 7/8 — opportunities + recommendations ─────────────────────────────────────────

def test_recommendation_names_a_controllable_lever_not_the_target_metric():
    class Bundle(_Bundle):
        recommendations_v2 = [_Recommendation(
            "Reduce attrition", "Launch a targeted retention plan for IT",
            "Attrition rose 15%, engagement fell 8%.", "Attrition stabilizes within 2 quarters",
            0.7, 0.6, "employee_attrition_rate")]

    adapter = _hr_adapter()
    rb = ebre.reason(Bundle(), adapter=adapter, metric="employee_attrition_rate", domain="hr")
    assert len(rb.recommendations) == 1
    rec = rb.recommendations[0]
    assert "Attrition Rate" not in rec.business_lever
    assert rec.validation_metric == "Attrition Rate"


def test_opportunity_ranking_orders_by_score_descending():
    class Bundle(_Bundle):
        risks = [_Risk("Low-value risk", "cost_per_hire", 0.2, 0.3, "minor", "monitor")]
        recommendations_v2 = [_Recommendation(
            "Reduce attrition", "Launch a targeted retention plan", "Attrition rose 15%.",
            "Stabilizes", 0.9, 0.9, "employee_attrition_rate")]

    adapter = _hr_adapter()
    rb = ebre.reason(Bundle(), adapter=adapter, metric="employee_attrition_rate", domain="hr")
    scores = [o.score for o in rb.opportunities]
    assert scores == sorted(scores, reverse=True)
    assert rb.opportunities[0].title == "Reduce attrition"


# ── Module 9 — contradictions ─────────────────────────────────────────────────────────────

def test_contradiction_when_inverse_kpis_move_the_same_direction():
    class Bundle(_Bundle):
        findings = [
            _Finding("employee_attrition_rate", "kpi_move", "negative", -5.0),
            _Finding("employee_retention_rate", "kpi_move", "negative", -3.0),
        ]

    adapter = _hr_adapter()
    rb = ebre.reason(Bundle(), adapter=adapter, metric="employee_attrition_rate", domain="hr")
    kinds = {c.kind for c in rb.contradictions}
    assert "inverse_kpi_same_direction" in kinds


def test_no_contradiction_when_inverse_kpis_move_oppositely():
    class Bundle(_Bundle):
        findings = [
            _Finding("employee_attrition_rate", "kpi_move", "negative", -5.0),
            _Finding("employee_retention_rate", "kpi_move", "positive", 5.0),
        ]

    adapter = _hr_adapter()
    rb = ebre.reason(Bundle(), adapter=adapter, metric="employee_attrition_rate", domain="hr")
    assert rb.contradictions == []


# ── Module 5 — pattern detector ───────────────────────────────────────────────────────────

def test_classify_shape_plateau():
    assert classify_shape([100.0, 100.5, 99.8, 100.2, 100.1])[0] == "plateau"


def test_classify_shape_acceleration():
    result = classify_shape([100.0, 105.0, 115.0, 135.0, 165.0])
    assert result is not None and result[0] == "acceleration"


def test_classify_shape_none_when_too_short():
    assert classify_shape([100.0, 101.0]) is None


# ── Module 12 — executive language ───────────────────────────────────────────────────────

def test_banned_phrase_detected():
    assert find_banned_phrases("We will build a growth engine next quarter.")


def test_unlabeled_percentage_detected():
    offenders = find_unlabeled_percentages("Digital contributed 18%.")
    assert offenders


def test_labeled_percentage_not_flagged():
    offenders = find_unlabeled_percentages("Digital drove 18% of revenue growth.")
    assert offenders == []


# ── no-adapter degradation ────────────────────────────────────────────────────────────────

def test_reason_degrades_honestly_with_no_adapter():
    rb = ebre.reason(_Bundle(), adapter=None, metric="Revenue", domain="finance")
    assert rb.objectives == []
    assert rb.priorities == []
    assert rb.notes  # honest note explaining the empty output
