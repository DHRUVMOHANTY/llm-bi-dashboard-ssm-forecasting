"""Phase 66B — Business Plausibility & Domain Validation Engine.

Covers all 7 rulesets against synthetic fixtures, including the mission brief's own headline
example (Retention = 8869%), plus the validator/sanitize orchestration end to end.
"""
from __future__ import annotations

import math

import business_plausibility as bp
from business_plausibility.constraints import parse_expected_range, resolve_range
from business_plausibility.models import (
    RULE_BUSINESS_SEMANTICS,
    RULE_DERIVED_KPI,
    RULE_DOMAIN_CONSTRAINT,
    RULE_FORECAST_PLAUSIBILITY,
    RULE_METRIC_RANGE,
    RULE_NARRATIVE_DUPLICATION,
)


# ── fixtures ────────────────────────────────────────────────────────────────────────────

class _Fig:
    def __init__(self, value=None, value_format="number", delta_pct=None, forecast_growth=None,
                confidence=None, scenario_best=None, scenario_worst=None):
        self.value = value
        self.value_format = value_format
        self.delta_pct = delta_pct
        self.forecast_growth = forecast_growth
        self.confidence = confidence
        self.scenario_best = scenario_best
        self.scenario_worst = scenario_worst
        self.invalid_reason = None


class _Registry:
    def __init__(self, figures: dict):
        self.figures = figures

    def get(self, name):
        return self.figures.get(name)


class _Bundle:
    def __init__(self, figures=None, drivers=None, risks=None, recs=None):
        self.figures = _Registry(figures or {})
        self.drivers = drivers or []
        self.risks = risks or []
        self.recommendations_v2 = recs or []


class _KPI:
    def __init__(self, name, concept_id, expected_range):
        self.name = name
        self.concept_id = concept_id
        self.expected_range = expected_range


class _Adapter:
    def __init__(self, kpis=None, available=True):
        self.is_available = available
        self._kpis = kpis or []

    def resolved_kpis(self, only_resolved: bool = True):
        return tuple(self._kpis)


class _Risk:
    def __init__(self, title, metric, impact="", mitigation=""):
        self.title = title
        self.metric = metric
        self.impact = impact
        self.mitigation = mitigation
        self.evidence = ["e"]


class _Rec:
    def __init__(self, title, metric, rationale="", action=""):
        self.title = title
        self.metric = metric
        self.rationale = rationale
        self.action = action


class _Driver:
    def __init__(self, metric):
        self.metric = metric


class _Briefing:
    def __init__(self, priorities=None, headline="", situation="", complication="", outlook=""):
        self.priorities = priorities or []
        self.headline = headline
        self.situation = situation
        self.complication = complication
        self.outlook = outlook


# ── Ruleset 1 + 6: metric range / domain constraints ───────────────────────────────────

def test_parse_expected_range_variants():
    assert parse_expected_range("0 .. 100") == (0.0, 100.0)
    assert parse_expected_range("-100 .. +") == (-100.0, None)
    assert parse_expected_range(">= 0") == (0.0, None)
    assert parse_expected_range("any") is None
    assert parse_expected_range("") is None
    assert parse_expected_range("implausibly large") is None   # unparseable prose -> no fabricated bound


def test_authored_range_catches_mission_headline_example():
    """The mission brief's own example: Retention = 8869% must be rejected against an authored
    0..100 range — this is the PRIMARY defense Ruleset 1/6 provide."""
    adapter = _Adapter(kpis=[_KPI("Retention Rate", "retention_rate", "0 .. 100")])
    bundle = _Bundle(figures={"Retention Rate": _Fig(value=8869.0, value_format="percent")})
    issues = bp.validate(bundle, adapter=adapter).issues
    range_issues = [i for i in issues if i.rule == RULE_DOMAIN_CONSTRAINT]
    assert len(range_issues) == 1
    assert range_issues[0].subject == "Retention Rate"
    assert range_issues[0].severity == "high"


def test_authored_range_catches_second_mission_example():
    adapter = _Adapter(kpis=[_KPI("Attrition Rate", "attrition_rate", "0 .. 100")])
    bundle = _Bundle(figures={"Attrition Rate": _Fig(value=1154.0, value_format="percent")})
    issues = bp.validate(bundle, adapter=adapter).issues
    assert any(i.rule == RULE_DOMAIN_CONSTRAINT and i.subject == "Attrition Rate" for i in issues)


def test_authored_range_permits_legitimate_wide_swings():
    """Capex Utilization=150 and Revenue Growth=-40 are legitimate per their own authored ranges
    (0..150 and -100..+ respectively) — must NOT be flagged."""
    adapter = _Adapter(kpis=[
        _KPI("Capex Utilization", "capex_utilization", "0 .. 150"),
        _KPI("Revenue Growth", "revenue_growth", "-100 .. +"),
    ])
    bundle = _Bundle(figures={
        "Capex Utilization": _Fig(value=150.0, value_format="percent"),
        "Revenue Growth": _Fig(value=-40.0, value_format="percent"),
    })
    issues = bp.validate(bundle, adapter=adapter).issues
    assert not any(i.rule in (RULE_METRIC_RANGE, RULE_DOMAIN_CONSTRAINT) for i in issues)


def test_fallback_smell_test_without_authored_range():
    """No adapter/KPI match at all — the generic fallback only rejects truly absurd values."""
    bound = resolve_range("Some Rate", "percent", None)
    assert bound == (-1000.0, 1000.0)
    bundle = _Bundle(figures={"Some Rate": _Fig(value=50000.0, value_format="percent")})
    issues = bp.validate(bundle, adapter=None).issues
    fallback_issues = [i for i in issues if i.rule == RULE_METRIC_RANGE]
    assert len(fallback_issues) == 1
    assert fallback_issues[0].severity == "medium"   # fallback is a weaker signal than an authored range


def test_no_fallback_bound_fabricated_for_currency():
    """Currency-format metrics get no generic fallback bound (too varied to safely guess)."""
    bundle = _Bundle(figures={"Net Income": _Fig(value=-999999.0, value_format="currency")})
    issues = bp.validate(bundle, adapter=None).issues
    assert not any(i.subject == "Net Income" for i in issues)


def test_sanitize_suppresses_invalid_value():
    adapter = _Adapter(kpis=[_KPI("Retention Rate", "retention_rate", "0 .. 100")])
    bundle = _Bundle(figures={"Retention Rate": _Fig(value=8869.0, value_format="percent")})
    report = bp.validate(bundle, adapter=adapter)
    n = bp.sanitize(bundle, report)
    assert n == 1
    fig = bundle.figures.get("Retention Rate")
    assert fig.value is None
    assert fig.invalid_reason == "Unavailable due to invalid metric computation."


# ── Ruleset 2: derived KPI computability ───────────────────────────────────────────────

def test_non_finite_value_marked_not_computable():
    bundle = _Bundle(figures={"Bad Ratio": _Fig(value=float("nan"))})
    issues = bp.validate(bundle).issues
    assert any(i.rule == RULE_DERIVED_KPI and i.subject == "Bad Ratio" for i in issues)


def test_non_finite_delta_marked_not_computable():
    bundle = _Bundle(figures={"Growth": _Fig(value=100.0, delta_pct=float("inf"))})
    issues = bp.validate(bundle).issues
    assert any(i.rule == RULE_DERIVED_KPI and i.subject == "Growth" for i in issues)


def test_sanitize_nulls_non_finite_fields():
    bundle = _Bundle(figures={"Bad Ratio": _Fig(value=float("nan"), delta_pct=float("inf"))})
    report = bp.validate(bundle)
    bp.sanitize(bundle, report)
    fig = bundle.figures.get("Bad Ratio")
    assert fig.value is None
    assert fig.delta_pct is None


def test_finite_values_pass():
    bundle = _Bundle(figures={"Revenue": _Fig(value=1000.0, delta_pct=5.0)})
    issues = bp.validate(bundle).issues
    assert not any(i.rule == RULE_DERIVED_KPI for i in issues)


# ── Ruleset 3: business semantic validation ────────────────────────────────────────────

def test_semantic_overreach_flagged_without_evidence():
    recs = [_Rec("r1", "Payroll Cost", rationale="Payroll Cost rose 12%, demonstrating strong "
                                                  "workforce capability this quarter.")]
    bundle = _Bundle(recs=recs)
    issues = bp.validate(bundle).issues
    assert any(i.rule == RULE_BUSINESS_SEMANTICS for i in issues)


def test_semantic_overreach_not_flagged_with_evidence():
    recs = [_Rec("r1", "Payroll Cost", rationale="Payroll Cost rose 12%, and training completion "
                                                  "and productivity both improved, indicating "
                                                  "stronger workforce capability.")]
    bundle = _Bundle(recs=recs)
    issues = bp.validate(bundle).issues
    assert not any(i.rule == RULE_BUSINESS_SEMANTICS for i in issues)


def test_semantic_rule_does_not_fire_on_unrelated_text():
    recs = [_Rec("r1", "Revenue", rationale="Revenue grew 8% driven by higher order volume.")]
    bundle = _Bundle(recs=recs)
    issues = bp.validate(bundle).issues
    assert not any(i.rule == RULE_BUSINESS_SEMANTICS for i in issues)


# ── Ruleset 4: forecast plausibility ────────────────────────────────────────────────────

def test_large_forecast_without_evidence_flagged():
    bundle = _Bundle(figures={"Revenue": _Fig(value=100.0, forecast_growth=-44.0)})
    issues = bp.validate(bundle).issues
    fc_issues = [i for i in issues if i.rule == RULE_FORECAST_PLAUSIBILITY]
    assert len(fc_issues) == 1
    assert "no confidence figure" in fc_issues[0].message
    assert "no best/worst scenario band" in fc_issues[0].message
    assert "no named driver" in fc_issues[0].message


def test_large_forecast_with_full_evidence_not_flagged():
    bundle = _Bundle(
        figures={"Revenue": _Fig(value=100.0, forecast_growth=-44.0, confidence=70.0,
                                 scenario_best=120.0, scenario_worst=80.0)},
        drivers=[_Driver("Revenue")],
    )
    issues = bp.validate(bundle).issues
    assert not any(i.rule == RULE_FORECAST_PLAUSIBILITY for i in issues)


def test_small_forecast_never_flagged_regardless_of_evidence():
    bundle = _Bundle(figures={"Revenue": _Fig(value=100.0, forecast_growth=5.0)})
    issues = bp.validate(bundle).issues
    assert not any(i.rule == RULE_FORECAST_PLAUSIBILITY for i in issues)


# ── Ruleset 5: narrative duplication / circular reasoning ──────────────────────────────

def test_duplicate_flagged_for_same_metric():
    briefing = _Briefing(priorities=[
        "Monitor Revenue for directional confirmation before committing resources.",
        "Monitor Revenue for directional confirmation before committing resources.",
    ])
    bundle = _Bundle()
    issues = bp.validate(bundle, briefing=briefing).issues
    assert any(i.rule == RULE_NARRATIVE_DUPLICATION for i in issues)


def test_shared_template_different_metrics_not_flagged():
    """The exact false positive found live on Northwind/Superstore: a shared sentence template
    applied to two DIFFERENT, legitimate metrics must not be flagged as duplication."""
    figures = {"Revenue": _Fig(value=1.0), "Customer Count": _Fig(value=2.0)}
    briefing = _Briefing(priorities=[
        "Monitor Revenue for directional confirmation before committing resources — the signal "
        "is not yet decisive enough to act on.",
        "Monitor Customer Count for directional confirmation before committing resources — the "
        "signal is not yet decisive enough to act on.",
    ])
    bundle = _Bundle(figures=figures)
    issues = bp.validate(bundle, briefing=briefing).issues
    assert not any(i.rule == RULE_NARRATIVE_DUPLICATION for i in issues)


def test_circular_risk_impact_mitigation_flagged():
    risks = [_Risk("r1", "Revenue", impact="Revenue may decline sharply.",
                   mitigation="Revenue may decline sharply.")]
    bundle = _Bundle(risks=risks)
    issues = bp.validate(bundle).issues
    assert any(i.rule == RULE_NARRATIVE_DUPLICATION for i in issues)


# ── Ruleset 7: confidence derivation ────────────────────────────────────────────────────

def test_confidence_reasons_never_empty():
    clean = bp.validate(_Bundle(figures={"Revenue": _Fig(value=100.0)}))
    assert clean.confidence_reasons
    assert clean.confidence_score == 100.0

    dirty_bundle = _Bundle(figures={"Bad": _Fig(value=float("nan"))})
    dirty = bp.validate(dirty_bundle)
    assert dirty.confidence_reasons
    assert dirty.confidence_score < 100.0


def test_confidence_score_bounded():
    many_bad_figures = {f"Metric{i}": _Fig(value=float("nan")) for i in range(20)}
    bundle = _Bundle(figures=many_bad_figures)
    report = bp.validate(bundle)
    assert 5.0 <= report.confidence_score <= 100.0


# ── validator orchestration ─────────────────────────────────────────────────────────────

def test_validate_never_raises_on_broken_bundle():
    class _Weird:
        pass
    report = bp.validate(_Weird())
    assert report.issues == []
    assert report.confidence_score == 100.0


def test_sanitize_returns_zero_on_clean_bundle():
    bundle = _Bundle(figures={"Revenue": _Fig(value=100.0, delta_pct=5.0)})
    report = bp.validate(bundle)
    assert bp.sanitize(bundle, report) == 0
