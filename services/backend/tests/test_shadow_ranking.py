"""
Shadow Ranking Validation Sprint — tests.

Uses real ``metric_intelligence.models.MetricProfile`` instances (lightweight, no I/O) so
``classify_metric``/``score_business_importance`` — the real production functions this package
deliberately reuses unchanged — see well-typed input, exactly as they would in production.

Run: pytest tests/test_shadow_ranking.py -q
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from evidence_coverage.models import EvidenceCoverage, MetricEvidence
from metric_intelligence.models import MetricProfile, MetricRole
from shadow_ranking.engine import compute_shadow_ranking, compute_shadow_score
from shadow_ranking.models import ShadowCandidateScore, ShadowRankingResult


def _profile(name, role=MetricRole.CURRENCY_ADDITIVE, tier=1, score=90.0, forecast_target=True):
    return MetricProfile(name=name, role=role, tier=tier, importance_score=score,
                         forecast_target=forecast_target, format_hint="currency")


def _evidence(forecast=None, drivers=None, risks=None, recommendations=None):
    return MetricEvidence(metric="x", forecast=forecast, drivers=drivers or [],
                          risks=risks or [], recommendations=recommendations or [])


class TestComputeShadowScore:
    def test_evidence_coverage_overrides_forecast_and_risk(self):
        p = _profile("Revenue")
        ec = EvidenceCoverage(candidates=["Revenue"], by_metric={
            "Revenue": _evidence(forecast=object(), risks=["r1"], drivers=["d1"],
                                 recommendations=["rec1"])})
        cs = compute_shadow_score("Revenue", p, adapter=None, bundle=None, evidence_coverage=ec)
        assert cs.components["forecast_relevance"] == 15.0
        assert cs.components["risk_contribution"] == 12.0
        assert cs.components["driver_strength"] == 8.0
        assert cs.components["recommendation_strength"] == 8.0

    def test_no_evidence_gives_zero_new_factors(self):
        p = _profile("Cost")
        ec = EvidenceCoverage(candidates=["Cost"], by_metric={"Cost": _evidence()})
        cs = compute_shadow_score("Cost", p, adapter=None, bundle=None, evidence_coverage=ec)
        assert cs.components["forecast_relevance"] == 0.0
        assert cs.components["risk_contribution"] == 0.0
        assert cs.components["driver_strength"] == 0.0
        assert cs.components["recommendation_strength"] == 0.0

    def test_candidate_beyond_coverage_cap_degrades_gracefully(self):
        """A candidate with no EvidenceCoverage entry at all must not crash — new factors default
        to 0, forecast/risk fall back to the production ImportanceBreakdown's own values."""
        p = _profile("Uncovered")
        ec = EvidenceCoverage(candidates=[], by_metric={})
        cs = compute_shadow_score("Uncovered", p, adapter=None, bundle=None, evidence_coverage=ec)
        assert cs.components["driver_strength"] == 0.0
        assert cs.components["recommendation_strength"] == 0.0

    def test_none_evidence_coverage_degrades_gracefully(self):
        p = _profile("NoCoverageAtAll")
        cs = compute_shadow_score("NoCoverageAtAll", p, adapter=None, bundle=None, evidence_coverage=None)
        assert cs.score >= 0.0


class TestComputeShadowRanking:
    def test_empty_inputs_return_none_winner(self):
        result = compute_shadow_ranking([], None, adapter=None, bundle=None, evidence_coverage=None)
        assert isinstance(result, ShadowRankingResult)
        assert result.winner is None

    def test_business_default_stays_when_no_operational_clears_margin(self):
        """The default (Business, well-evidenced) should NOT be displaced by an Operational
        candidate that has no real evidence — the materiality margin must hold."""
        default = _profile("Maintenance Cost", role=MetricRole.CURRENCY_ADDITIVE, tier=1, score=97.0)
        weak_op = _profile("Pressure", role=MetricRole.PER_UNIT, tier=4, score=30.0, forecast_target=False)
        ec = EvidenceCoverage(candidates=["Maintenance Cost", "Pressure"], by_metric={
            "Maintenance Cost": _evidence(forecast=object(), risks=["r"], drivers=["d"], recommendations=["c"]),
            "Pressure": _evidence(),
        })
        result = compute_shadow_ranking([default, weak_op], "Maintenance Cost", adapter=None,
                                        bundle=None, evidence_coverage=ec)
        assert result.winner == "Maintenance Cost"

    def test_business_default_replaced_when_operational_clears_margin(self):
        """An Operational candidate with a full, rich evidence vector (forecast+risk+driver+rec)
        vs. an unevidenced Business default should clear the cross-class materiality margin."""
        default = _profile("Some Cost", role=MetricRole.CURRENCY_ADDITIVE, tier=1, score=60.0)
        rich_op = _profile("Efficiency Rate", role=MetricRole.PER_UNIT, tier=4, score=30.0)
        ec = EvidenceCoverage(candidates=["Some Cost", "Efficiency Rate"], by_metric={
            "Some Cost": _evidence(),
            "Efficiency Rate": _evidence(forecast=object(), risks=["r"], drivers=["d"], recommendations=["c"]),
        })
        result = compute_shadow_ranking([default, rich_op], "Some Cost", adapter=None,
                                        bundle=None, evidence_coverage=ec)
        assert result.winner == "Efficiency Rate"

    def test_gate_reason_always_populated(self):
        default = _profile("Revenue", tier=1, score=100.0)
        result = compute_shadow_ranking([default], "Revenue", adapter=None, bundle=None,
                                        evidence_coverage=None)
        assert result.gate_reason  # non-empty string explaining the decision

    def test_never_mutates_input_profiles(self):
        """A pure function — the shadow engine must not mutate the profile objects it's handed."""
        p1 = _profile("A", score=90.0)
        p2 = _profile("B", role=MetricRole.PER_UNIT, tier=4, score=30.0)
        snapshot = (p1.model_copy(), p2.model_copy())
        compute_shadow_ranking([p1, p2], "A", adapter=None, bundle=None, evidence_coverage=None)
        assert p1 == snapshot[0]
        assert p2 == snapshot[1]
