"""Phase 71 — Failure Attribution & Root Cause Analysis Engine.

Unit tests against hand-built ``ParsedDashboard``/``DashboardScore`` fixtures (fast, pins exact
behavior) — the real 76-dashboard corpus is exercised live via ``run_root_cause_analysis()``, see
``PHASE_71_REPORT.md`` for that result.
"""
from __future__ import annotations

from analytics_evaluation.models import (
    ConfidenceRecord, DashboardScore, DriverRecord, Finding, ForecastRecord, KPIRecord,
    ParsedDashboard, RecommendationRecord,
)

from analytics_root_cause.cause_ranker import cluster_failures, module_impact, priority_matrix, rule_impact
from analytics_root_cause.confidence_trace import trace_confidence
from analytics_root_cause.driver_trace import trace_driver
from analytics_root_cause.failure_attributor import ATTRIBUTION_TABLE, attribute_dashboard, attribute_finding
from analytics_root_cause.forecast_trace import trace_forecast
from analytics_root_cause.headline_trace import trace_headline
from analytics_root_cause.models import Attribution
from analytics_root_cause.objective_trace import trace_objective
from analytics_root_cause.recommendation_trace import trace_recommendation
from analytics_root_cause.trace_graph import build_cascade


def _dash(**kwargs) -> ParsedDashboard:
    base = dict(dashboard_id="d1", file_name="d1.json", domain="hr")
    base.update(kwargs)
    return ParsedDashboard(**base)


# ── failure_attributor ───────────────────────────────────────────────────────────────────────

def test_all_20_failure_codes_have_an_attribution():
    for code in (f"F{n:03d}" for n in range(1, 21)):
        assert code in ATTRIBUTION_TABLE, code


def test_attribute_finding_returns_grounded_module_and_repair():
    finding = Finding("F001", "high", "d1", "Headline names Payroll Cost over Attrition Rate.")
    attribution = attribute_finding(_dash(), finding)
    assert attribution.code == "F001"
    assert "executive_metric_intelligence" in attribution.module
    assert attribution.repair


def test_unmapped_code_degrades_honestly():
    finding = Finding("F999", "medium", "d1", "made up")
    attribution = attribute_finding(_dash(), finding)
    assert attribution.module == "unknown"
    assert "No attribution authored" in attribution.root_cause


def test_attribute_dashboard_covers_every_finding():
    findings = [Finding("F001", "high", "d1", "a"), Finding("F004", "medium", "d1", "b")]
    attributions = attribute_dashboard(_dash(), findings)
    assert [a.code for a in attributions] == ["F001", "F004"]


# ── cause_ranker ──────────────────────────────────────────────────────────────────────────────

def test_module_impact_ranks_by_dashboard_count():
    attributions = [
        Attribution("F001", "d1", "rc", "moduleA", "rule1", "repair1"),
        Attribution("F001", "d2", "rc", "moduleA", "rule1", "repair1"),
        Attribution("F005", "d1", "rc", "moduleB", "rule2", "repair2"),
    ]
    impacts = module_impact(attributions, total_dashboards=2)
    assert impacts[0].module == "moduleA"
    assert len(impacts[0].dashboard_ids) == 2


def test_rule_impact_groups_by_rule_and_module():
    attributions = [
        Attribution("F001", "d1", "rc", "moduleA", "rule1", "repair1"),
        Attribution("F002", "d1", "rc", "moduleA", "rule1", "repair1"),
    ]
    rules = rule_impact(attributions)
    assert len(rules) == 1
    assert rules[0].failure_count == 2


def test_priority_matrix_ranks_by_distinct_dashboards_fixed():
    attributions = [
        Attribution("F001", "d1", "rc", "m", "r", "Fix A"),
        Attribution("F002", "d1", "rc", "m", "r", "Fix A"),   # same dashboard, same repair
        Attribution("F005", "d2", "rc", "m2", "r2", "Fix B"),
        Attribution("F005", "d3", "rc", "m2", "r2", "Fix B"),
    ]
    ranked = priority_matrix(attributions)
    assert ranked[0].repair == "Fix B"          # fixes 2 distinct dashboards
    assert len(ranked[0].dashboard_ids) == 2
    assert ranked[1].repair == "Fix A"
    assert len(ranked[1].dashboard_ids) == 1    # only 1 distinct dashboard despite 2 findings


def test_cluster_failures_groups_by_rule_within_code():
    attributions = [
        Attribution("F001", "d1", "rc", "m", "ruleX", "repair"),
        Attribution("F001", "d2", "rc", "m", "ruleX", "repair"),
        Attribution("F001", "d3", "rc", "m", "ruleY", "repair"),
    ]
    clusters = cluster_failures(attributions)
    assert clusters["F001"]["ruleX"] == 2
    assert clusters["F001"]["ruleY"] == 1


# ── headline_trace / objective_trace ─────────────────────────────────────────────────────────

def test_headline_trace_degrades_honestly_without_resolvable_pack():
    dash = _dash(domain="unclassified", headline="Sales Has Plateaued",
                 kpis=[KPIRecord(metric="Sales", format="currency")])
    trace = trace_headline(dash)
    assert trace.live_verified is False
    assert trace.steps[-1].value == "Sales Has Plateaued"


def test_objective_trace_na_for_domain_with_no_checklist():
    trace = trace_objective(_dash(domain="retail"))
    assert trace.steps[0].value == "n/a"


def test_objective_trace_reports_missing_concepts():
    dash = _dash(domain="hr", headline="Payroll Cost Has Plateaued",
                 kpis=[KPIRecord(metric="Payroll Cost", format="currency")])
    trace = trace_objective(dash)
    missing_step = next(s for s in trace.steps if s.stage == "missing_concepts")
    assert "retention" in missing_step.value.lower()
    assert "attrition" in missing_step.value.lower()


# ── recommendation_trace / driver_trace / forecast_trace ────────────────────────────────────

def test_recommendation_trace_flags_unsupported():
    rec = RecommendationRecord(title="Do X", metric="Revenue")
    trace = trace_recommendation(_dash(), rec)
    verdict = next(s for s in trace.steps if s.stage == "verdict")
    assert verdict.value == "unsupported"


def test_driver_trace_flags_impossible_contribution():
    driver = DriverRecord(title="X", metric="Revenue", evidence="ev", contribution_pct=150.0)
    trace = trace_driver(_dash(), driver)
    bounds_step = next(s for s in trace.steps if s.stage == "bounds_check")
    assert "NO" in bounds_step.value


def test_forecast_trace_flags_generic():
    forecast = ForecastRecord(metric="Revenue", confidence=None, has_scenarios=False)
    trace = trace_forecast(_dash(), forecast)
    verdict = next(s for s in trace.steps if s.stage == "verdict")
    assert verdict.value == "generic"


# ── confidence_trace ──────────────────────────────────────────────────────────────────────────

def test_confidence_trace_deductions_reconcile_to_final_score():
    dash = _dash(confidence=ConfidenceRecord(
        score=42.7, label="Low",
        factors={"forecastConfidence": 71.5, "entityConfidence": 35.0, "riskCertainty": 83.0,
                 "opportunityQuality": 30.0, "driverReliability": 78.0, "traceability": 40.0}))
    breakdown = trace_confidence(dash)
    assert breakdown is not None
    total_deduction = sum(-d.deduction for d in breakdown.deductions)
    assert abs((100.0 - total_deduction) - breakdown.final_score) < 0.5


def test_confidence_trace_na_without_factors():
    assert trace_confidence(_dash()) is None


# ── trace_graph (cascade) ────────────────────────────────────────────────────────────────────

def test_cascade_detected_across_stages():
    score = DashboardScore(dashboard_id="d1", domain="hr", dimension_scores={}, overall=0,
                           findings=[Finding("F001", "high", "d1", "headline"),
                                     Finding("F011", "high", "d1", "recommendation")])
    cascade = build_cascade(score)
    assert cascade is not None
    assert cascade.depth == 2
    assert cascade.chain == ("F001", "F011")


def test_no_cascade_for_single_stage_failures():
    score = DashboardScore(dashboard_id="d1", domain="hr", dimension_scores={}, overall=0,
                           findings=[Finding("F001", "high", "d1", "a"), Finding("F002", "high", "d1", "b")])
    assert build_cascade(score) is None
