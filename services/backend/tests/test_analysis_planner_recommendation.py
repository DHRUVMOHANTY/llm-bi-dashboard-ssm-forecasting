"""
Phase 27 S5 — tests for the Recommendation Engine.

Proves recommendations are structured (action/rationale/expected_impact/urgency/confidence),
evidence-backed (name the metric + cite a magnitude or forecast), urgency escalates with a
deteriorating forecast and is capped for upside, confidence blends insight + forecast quality,
and the plan carries them in rank order.

Run: pytest tests/test_analysis_planner_recommendation.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from analysis_planner import Recommendation, build_analysis_plan, build_recommendation, build_recommendations


# ── Fakes ─────────────────────────────────────────────────────────────────────

def _insight(metric="Revenue", severity="high", confidence=0.7, magnitude_pct=-18.0,
             category="risk", polarity="negative"):
    return SimpleNamespace(metric=metric, severity=severity, confidence=confidence,
                           magnitude_pct=magnitude_pct, category=category, polarity=polarity,
                           observation="obs", recommendation="prose rec")


def _forecast(quality_label="high", projected_growth_pct=-10.0, horizon=12, grain="month",
              scenario_best=1_300_000.0, scenario_worst=700_000.0, renderable=True):
    return SimpleNamespace(quality_label=quality_label, projected_growth_pct=projected_growth_pct,
                           horizon=horizon, grain=grain, scenario_best=scenario_best,
                           scenario_worst=scenario_worst, renderable=renderable)


def _pa(polarity="negative"):
    from narrative_polarity.models import Polarity, PolarityAssessment
    return PolarityAssessment(polarity=Polarity(polarity))


# ── Structure ─────────────────────────────────────────────────────────────────

class TestStructure:
    def test_has_all_fields(self):
        r = build_recommendation(_insight())
        for f in ("action", "rationale", "expected_impact", "urgency", "confidence"):
            assert getattr(r, f) not in (None, "")

    def test_urgency_in_vocabulary(self):
        r = build_recommendation(_insight())
        assert r.urgency in ("critical", "high", "medium", "low")

    def test_confidence_is_fraction(self):
        r = build_recommendation(_insight(confidence=0.8))
        assert 0.0 <= r.confidence <= 1.0


# ── Evidence-backed, never generic ────────────────────────────────────────────

class TestEvidenceBacked:
    def test_action_names_the_metric(self):
        r = build_recommendation(_insight(metric="Gross Margin"))
        assert "Gross Margin" in r.action

    def test_rationale_cites_magnitude(self):
        r = build_recommendation(_insight(metric="Revenue", magnitude_pct=-22.0))
        assert "22.0%" in r.rationale

    def test_rationale_cites_forecast_when_present(self):
        r = build_recommendation(_insight(), forecast=_forecast(projected_growth_pct=-9.0))
        assert "forecast" in r.rationale.lower()
        assert "9.0%" in r.rationale

    def test_expected_impact_cites_worst_case_for_negative(self):
        r = build_recommendation(_insight(metric="Revenue", polarity="negative"),
                                 forecast=_forecast(scenario_worst=700_000.0))
        assert "$700K" in r.expected_impact

    def test_expected_impact_cites_best_case_for_positive(self):
        r = build_recommendation(
            _insight(metric="Revenue", polarity="positive", category="growth", magnitude_pct=20.0),
            forecast=_forecast(projected_growth_pct=12.0, scenario_best=1_300_000.0))
        assert "$1.3M" in r.expected_impact


# ── Urgency logic ─────────────────────────────────────────────────────────────

class TestUrgency:
    def test_deteriorating_forecast_escalates_negative(self):
        no_fc = build_recommendation(_insight(severity="high", polarity="negative"))
        with_fc = build_recommendation(_insight(severity="high", polarity="negative"),
                                       forecast=_forecast(projected_growth_pct=-12.0))
        assert _rank(with_fc.urgency) > _rank(no_fc.urgency)

    def test_critical_negative_with_bad_forecast_is_critical(self):
        r = build_recommendation(_insight(severity="critical", polarity="negative"),
                                 forecast=_forecast(projected_growth_pct=-15.0))
        assert r.urgency == "critical"

    def test_positive_capped_at_high(self):
        r = build_recommendation(_insight(severity="critical", polarity="positive",
                                          category="growth", magnitude_pct=30.0))
        assert _rank(r.urgency) <= _rank("high")

    def test_positive_forecast_does_not_escalate(self):
        r = build_recommendation(_insight(severity="medium", polarity="positive", category="growth"),
                                 forecast=_forecast(projected_growth_pct=14.0))
        assert _rank(r.urgency) <= _rank("high")

    def test_broadly_positive_deck_tempers_noncritical(self):
        hot = build_recommendation(_insight(severity="high", polarity="negative"),
                                   forecast=_forecast(projected_growth_pct=-12.0))
        tempered = build_recommendation(_insight(severity="high", polarity="negative"),
                                        forecast=_forecast(projected_growth_pct=-12.0),
                                        polarity_assessment=_pa("positive"))
        assert _rank(tempered.urgency) <= _rank(hot.urgency)


def _rank(u):
    return {"low": 0, "medium": 1, "high": 2, "critical": 3}[u]


# ── Confidence blend ──────────────────────────────────────────────────────────

class TestConfidence:
    def test_high_quality_forecast_raises_confidence(self):
        lo = build_recommendation(_insight(confidence=0.5))
        hi = build_recommendation(_insight(confidence=0.5), forecast=_forecast("high"))
        assert hi.confidence > lo.confidence

    def test_confidence_label_thresholds(self):
        assert build_recommendation(_insight(confidence=0.9)).confidence_label == "high"
        assert build_recommendation(_insight(confidence=0.5)).confidence_label == "moderate"
        assert build_recommendation(_insight(confidence=0.2)).confidence_label == "low"


# ── Category-specific actions ─────────────────────────────────────────────────

class TestCategoryActions:
    def test_forecast_insight_action_is_planning(self):
        r = build_recommendation(_insight(category="forecast", polarity="positive", magnitude_pct=10.0))
        assert "forecast" in r.action.lower() and "planning" in r.action.lower()

    def test_negative_significant_calls_for_root_cause(self):
        r = build_recommendation(_insight(polarity="negative", magnitude_pct=-25.0))
        assert "root-cause" in r.action.lower() or "root cause" in r.action.lower()

    def test_positive_significant_calls_for_double_down(self):
        r = build_recommendation(_insight(polarity="positive", category="growth", magnitude_pct=22.0))
        assert "double down" in r.action.lower()


# ── batch ─────────────────────────────────────────────────────────────────────

class TestBatch:
    def test_preserves_input_order(self):
        ins = [_insight("A"), _insight("B"), _insight("C")]
        recs = build_recommendations(ins)
        assert [r.metric for r in recs] == ["A", "B", "C"]

    def test_accepts_prioritized_insight_wrapper(self):
        wrapped = SimpleNamespace(insight=_insight("Revenue"))
        recs = build_recommendations([wrapped])
        assert recs[0].metric == "Revenue"

    def test_matches_forecast_by_metric(self):
        recs = build_recommendations([_insight("Revenue", polarity="negative")],
                                     forecasts={"Revenue": _forecast(scenario_worst=500_000.0)})
        assert "$500K" in recs[0].expected_impact


# ── Plan integration ──────────────────────────────────────────────────────────

def _measure(name, fmt="currency", mtype="additive", agg="SUM"):
    return SimpleNamespace(name=name, format_hint=fmt, metric_type=mtype, aggregation=agg)


def _model():
    return SimpleNamespace(
        name="T",
        all_measures=lambda: [_measure("Revenue")],
        all_dimensions=lambda: [SimpleNamespace(name="Category", kind="categorical",
                                                cardinality=8, is_high_cardinality=False)],
        all_time_dimensions=lambda: [SimpleNamespace(name="OrderDate")],
    )


class TestPlanIntegration:
    def test_plan_carries_recommendations_in_rank_order(self):
        bundle = SimpleNamespace(
            findings=[],
            # "Discount" is neutral with a 2% move and no forecast — below the Work Item 4
            # materiality gate, so it is honestly dropped rather than padded with a generic
            # "monitor" placeholder. Only the material Revenue insight survives.
            insights=[_insight("Discount", severity="low", magnitude_pct=2.0, category="general", polarity="neutral"),
                      _insight("Revenue", severity="critical", magnitude_pct=30.0, category="risk", polarity="negative")],
            forecasts={}, archetype_id="risk_alert", source_name="T", polarity=_pa("negative"))
        plan = build_analysis_plan("revenue", bundle, _model())
        assert len(plan.recommendations) == 1
        assert plan.recommendations[0].metric == "Revenue"
        assert isinstance(plan.recommendations[0], Recommendation)

    def test_weak_neutral_insight_yields_no_recommendation(self):
        """Work Item 4 — insufficient evidence means no recommendation, not a generic one."""
        r = build_recommendation(_insight("Discount", magnitude_pct=1.0, category="general",
                                          polarity="neutral", severity="low"))
        assert r is None

    def test_neutral_insight_with_material_forecast_still_gets_a_recommendation(self):
        """A neutral insight with no magnitude but a material forecast signal still counts as
        evidence — the gate checks for ANY material signal, not magnitude specifically."""
        r = build_recommendation(
            _insight("Backlog", magnitude_pct=None, category="general", polarity="neutral"),
            forecast=_forecast(projected_growth_pct=8.0))
        assert r is not None

    def test_no_insights_no_recommendations(self):
        bundle = SimpleNamespace(findings=[], insights=[], forecasts={},
                                 archetype_id="steady_state", source_name="T")
        plan = build_analysis_plan("revenue", bundle, _model())
        assert plan.recommendations == []
