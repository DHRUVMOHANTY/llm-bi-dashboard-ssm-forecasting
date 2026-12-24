"""Phase 70 — Analytics Evaluation & Benchmarking Framework.

Unit tests against small, hand-built ``ParsedDashboard`` fixtures (not the real corpus — the real
corpus is exercised via ``analytics_evaluation.run_evaluation()`` directly, see
``PHASE_70_REPORT.md`` for that live result), so these tests stay fast and pin exact behavior.
"""
from __future__ import annotations

from analytics_evaluation import scorecard
from analytics_evaluation.business_objective_evaluator import evaluate_business_objectives
from analytics_evaluation.confidence_evaluator import evaluate_confidence
from analytics_evaluation.dashboard_loader import CANONICAL_DOMAINS, classify_domain
from analytics_evaluation.driver_evaluator import evaluate_drivers
from analytics_evaluation.duplication_evaluator import evaluate_duplication
from analytics_evaluation.headline_evaluator import EXCELLENT, GOOD, INCORRECT, WEAK, evaluate_headline
from analytics_evaluation.models import (
    ConfidenceRecord, DriverRecord, KPIRecord, ParsedDashboard, RecommendationRecord,
)
from analytics_evaluation.money_bias_detector import money_bias_score
from analytics_evaluation.recommendation_evaluator import evaluate_recommendations


def _dash(**kwargs) -> ParsedDashboard:
    base = dict(dashboard_id="d1", file_name="d1.json", domain="hr")
    base.update(kwargs)
    return ParsedDashboard(**base)


# ── domain classification ────────────────────────────────────────────────────────────────────

def test_classify_domain_by_dataset_filename():
    assert classify_domain({"datasetId": "csv:/app/data/hr_data.csv", "industry": "Business"}) == "hr"


def test_classify_domain_unclassified_when_nothing_matches():
    assert classify_domain({"datasetId": "sqlite:/tmp/biz.db", "industry": "Business"}) == "unclassified"


def test_all_14_canonical_domains_have_a_sample_path():
    assert len(CANONICAL_DOMAINS) == 14
    for spec in CANONICAL_DOMAINS.values():
        assert spec["path"]


# ── headline evaluator ───────────────────────────────────────────────────────────────────────

def test_headline_incorrect_when_missing():
    quality, findings = evaluate_headline(_dash(headline=""))
    assert quality == INCORRECT
    assert findings[0].code == "F001"


def test_headline_weak_when_generic_template():
    quality, findings = evaluate_headline(_dash(headline="Sales Has Plateaued"))
    assert quality == WEAK
    assert findings[0].code == "F020"


def test_headline_incorrect_when_money_kpi_chosen_over_ratio_alternative():
    dash = _dash(headline="Payroll Cost Has Grown",
                 kpis=[KPIRecord(metric="Payroll Cost", format="currency"),
                       KPIRecord(metric="Employee Attrition Rate", format="percent")])
    quality, findings = evaluate_headline(dash)
    assert quality == INCORRECT
    codes = {f.code for f in findings}
    assert "F002" in codes and "F018" in codes


def test_headline_excellent_when_ratio_kpi_named():
    dash = _dash(headline="Employee Attrition Rate Is Rising",
                 kpis=[KPIRecord(metric="Employee Attrition Rate", format="percent")])
    quality, findings = evaluate_headline(dash)
    assert quality == EXCELLENT
    assert findings == []


def test_headline_good_when_money_kpi_but_no_ratio_alternative():
    dash = _dash(headline="Revenue Is Rising", kpis=[KPIRecord(metric="Revenue", format="currency")])
    quality, findings = evaluate_headline(dash)
    assert quality == GOOD
    assert findings == []


def test_headline_not_flagged_generic_when_template_names_a_real_kpi():
    """Evaluator Validation Sprint, Step 5/9 — ``is_generic_headline`` pattern-matches the fixed
    archetype phrase ("{metric} Has Plateaued"), which every headline that archetype ever emits
    contains, whether or not ``{metric}`` was filled with a real, specific KPI. F020 must not fire
    when the headline resolves to an actual KPI on the dashboard — that IS a specific business
    concept named, the opposite of "generic". This is the confirmed root cause of Headline Accuracy
    staying flat across the Executive Quality Sprint despite a verified narrative_ground.py fix."""
    dash = _dash(headline="Maintenance Cost Has Plateaued",
                 kpis=[KPIRecord(metric="Maintenance Cost", format="currency")])
    quality, findings = evaluate_headline(dash)
    assert "F020" not in {f.code for f in findings}
    assert quality != WEAK


def test_headline_still_flagged_generic_when_nothing_resolves():
    """The un-fillable-template case ("The Business Is Standing Still", no KPI tiles at all) is
    still genuinely generic and must still be flagged."""
    quality, findings = evaluate_headline(_dash(headline="The Business Is Standing Still", kpis=[]))
    assert "F020" in {f.code for f in findings}
    assert quality == WEAK


def test_money_bias_score_matches_headline_evaluator():
    dash = _dash(headline="Payroll Cost Has Grown",
                 kpis=[KPIRecord(metric="Payroll Cost", format="currency"),
                       KPIRecord(metric="Employee Attrition Rate", format="percent")])
    assert money_bias_score(dash) == 100.0


# ── driver / recommendation evaluators ───────────────────────────────────────────────────────

def test_drivers_na_when_none_present():
    score, findings = evaluate_drivers(_dash())
    assert score is None and findings == []


def test_driver_unsupported_flagged():
    dash = _dash(drivers=[DriverRecord(title="X driver", metric="Revenue", evidence="")])
    score, findings = evaluate_drivers(dash)
    assert score == 0.0
    assert findings[0].code == "F007"


def test_driver_contribution_over_100_flagged():
    dash = _dash(drivers=[DriverRecord(title="X", metric="Revenue", evidence="ev", confidence=0.8,
                                       contribution_pct=180.0)])
    _, findings = evaluate_drivers(dash)
    assert any(f.code == "F014" for f in findings)


def test_recommendation_unsupported_and_not_actionable():
    dash = _dash(recommendations=[RecommendationRecord(title="Do something", metric="Revenue")])
    score, findings = evaluate_recommendations(dash)
    codes = {f.code for f in findings}
    assert "F003" in codes and "F011" in codes
    assert score == 0.0


def test_recommendation_supported_and_actionable_passes():
    dash = _dash(recommendations=[RecommendationRecord(
        title="Reduce attrition", metric="Employee Attrition Rate", action="Launch a retention plan",
        rationale="Attrition rose 15%.", confidence=0.7)])
    score, findings = evaluate_recommendations(dash)
    assert score == 100.0
    assert findings == []


# ── confidence evaluator ─────────────────────────────────────────────────────────────────────

def test_confidence_na_when_no_score():
    score, findings = evaluate_confidence(_dash())
    assert score is None and findings == []


def test_confidence_unexplained_flagged():
    dash = _dash(confidence=ConfidenceRecord(score=80.0, label="High"))
    score, findings = evaluate_confidence(dash)
    assert findings[0].code == "F008"


def test_confidence_inflation_flagged():
    dash = _dash(confidence=ConfidenceRecord(
        score=90.0, label="High", factors={"forecastConfidence": 40.0, "entityConfidence": 30.0}))
    _, findings = evaluate_confidence(dash)
    assert any("inflation" in f.message.lower() or f.code == "F008" for f in findings)


def test_confidence_consistent_not_flagged():
    dash = _dash(confidence=ConfidenceRecord(
        score=75.0, label="Good", factors={"forecastConfidence": 78.0, "entityConfidence": 72.0}))
    score, findings = evaluate_confidence(dash)
    assert findings == []
    assert score == 100.0


# ── business objective evaluator ─────────────────────────────────────────────────────────────

def test_objective_na_for_domain_with_no_expected_concepts():
    pct, findings = evaluate_business_objectives(_dash(domain="retail"))
    assert pct is None and findings == []


def test_objective_concept_found_via_kpi_tile_even_with_empty_narrative():
    """A dashboard whose drivers/risks/recommendations are all empty this period can still
    legitimately discuss Attrition/Retention purely via KPI tiles — this must count as coverage,
    not a false F006."""
    dash = _dash(domain="hr", headline="Payroll Cost Has Plateaued", kpis=[
        KPIRecord(metric="Employee Attrition Rate", format="percent"),
        KPIRecord(metric="Employee Retention Rate", format="percent"),
    ])
    pct, findings = evaluate_business_objectives(dash)
    codes = {f.code for f in findings}
    assert "attrition" not in [f.message for f in findings]  # not flagged missing
    assert pct == 50.0  # attrition + retention present; hiring + engagement missing
    assert len([f for f in findings if "attrition" in f.message.lower()]) == 0


def test_objective_hr_payroll_dominance_flagged():
    dash = _dash(domain="hr", headline="Payroll Cost Has Plateaued",
                 kpis=[KPIRecord(metric="Payroll Cost", format="currency")])
    _, findings = evaluate_business_objectives(dash)
    assert any("payroll appears to be dominating" in f.message for f in findings)


# ── duplication evaluator ────────────────────────────────────────────────────────────────────

def test_duplication_flags_near_identical_blocks():
    dash = _dash(
        headline="Revenue is growing fast this quarter",
        executive_summary="Revenue is growing fast this quarter across every region")
    pct, findings = evaluate_duplication(dash)
    assert pct > 0
    assert any(f.code == "F004" for f in findings)


def test_duplication_zero_for_unrelated_text():
    dash = _dash(headline="Revenue is up", executive_summary="Customer churn is a growing concern")
    pct, findings = evaluate_duplication(dash)
    assert pct == 0.0
    assert findings == []


# ── scorecard ─────────────────────────────────────────────────────────────────────────────────

def test_score_dashboard_produces_all_10_dimensions():
    dash = _dash(headline="Employee Attrition Rate Is Rising",
                 kpis=[KPIRecord(metric="Employee Attrition Rate", format="percent")])
    result = scorecard.score_dashboard(dash)
    assert len(result.dimension_scores) == 10
    assert 0.0 <= result.overall <= 100.0
