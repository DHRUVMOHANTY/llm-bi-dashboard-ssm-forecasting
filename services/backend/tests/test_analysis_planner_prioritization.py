"""
Phase 27 S4 — tests for Insight Prioritization.

Proves insights are ranked by the four-factor blend (business impact, strategic importance,
confidence, forecast effect) — NOT by metric availability — and that the most important
insight surfaces first, both standalone and through the AnalysisPlan.

Run: pytest tests/test_analysis_planner_prioritization.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from analysis_planner import PrioritizedInsight, build_analysis_plan, prioritize_insights


# ── Fakes ─────────────────────────────────────────────────────────────────────

def _insight(metric="Revenue", severity="high", confidence=0.7, magnitude_pct=15.0,
             category="growth", polarity="positive"):
    return SimpleNamespace(
        metric=metric, observation=f"{metric} observation", recommendation=f"do something about {metric}",
        severity=severity, confidence=confidence, magnitude_pct=magnitude_pct,
        category=category, polarity=polarity,
    )


def _forecast(quality_label="high", projected_growth_pct=12.0):
    return SimpleNamespace(quality_label=quality_label, projected_growth_pct=projected_growth_pct)


def _ranking(*pairs):
    """pairs of (name, importance_score)."""
    from metric_intelligence.models import MetricProfile, MetricRanking, MetricRole
    return MetricRanking(profiles=[
        MetricProfile(name=n, role=MetricRole.OTHER, tier=4, importance_score=s) for n, s in pairs
    ])


# ── Basic ranking ──────────────────────────────────────────────────────────────

class TestBasicRanking:
    def test_returns_prioritized_insights(self):
        out = prioritize_insights([_insight()])
        assert len(out) == 1
        assert isinstance(out[0], PrioritizedInsight)

    def test_rank_assigned_sequentially(self):
        out = prioritize_insights([_insight("A"), _insight("B"), _insight("C")])
        assert [p.priority.rank for p in out] == [1, 2, 3]

    def test_sorted_by_score_desc(self):
        out = prioritize_insights([_insight("A"), _insight("B")])
        assert out[0].priority.score >= out[1].priority.score

    def test_empty_returns_empty(self):
        assert prioritize_insights([]) == []

    def test_components_populated(self):
        p = prioritize_insights([_insight()])[0].priority
        for f in ("business_impact", "strategic_importance", "confidence", "forecast_effect", "score"):
            assert getattr(p, f) >= 0


# ── Business impact factor ────────────────────────────────────────────────────

class TestBusinessImpact:
    def test_critical_outranks_low_at_equal_metric(self):
        crit = _insight("Revenue", severity="critical", magnitude_pct=40.0)
        low = _insight("Revenue", severity="low", magnitude_pct=2.0)
        out = prioritize_insights([low, crit])
        assert out[0].severity == "critical"

    def test_larger_magnitude_scores_higher_impact(self):
        big = prioritize_insights([_insight("A", magnitude_pct=45.0)])[0]
        small = prioritize_insights([_insight("A", magnitude_pct=3.0)])[0]
        assert big.priority.business_impact > small.priority.business_impact


# ── Strategic importance — "not by availability" ──────────────────────────────

class TestStrategicImportance:
    def test_strategic_metric_outranks_trivial_at_equal_move(self):
        # Same severity/magnitude/confidence; only strategic importance differs.
        revenue = _insight("Revenue", severity="medium", magnitude_pct=10.0, category="general")
        discount = _insight("Discount", severity="medium", magnitude_pct=10.0, category="general")
        ranking = _ranking(("Revenue", 95.0), ("Discount", 28.0))
        out = prioritize_insights([discount, revenue], ranking=ranking)
        assert out[0].metric == "Revenue"   # importance wins, not order or availability

    def test_importance_score_reflected(self):
        ranking = _ranking(("Revenue", 95.0))
        p = prioritize_insights([_insight("Revenue", category="general")], ranking=ranking)[0]
        assert p.priority.strategic_importance == 95.0

    def test_humanized_name_matches_ranking(self):
        # insight.metric is humanized; ranking carries the same business name.
        ranking = _ranking(("Customer Count", 66.0))
        p = prioritize_insights([_insight("Customer Count", category="general")], ranking=ranking)[0]
        assert p.priority.strategic_importance == 66.0

    def test_category_fallback_without_ranking(self):
        growth = prioritize_insights([_insight("X", category="growth")])[0]
        general = prioritize_insights([_insight("Y", category="general")])[0]
        assert growth.priority.strategic_importance > general.priority.strategic_importance


# ── Forecast effect factor ────────────────────────────────────────────────────

class TestForecastEffect:
    def test_forecast_on_metric_raises_score(self):
        with_fc = prioritize_insights([_insight("Revenue")],
                                      forecasts={"Revenue": _forecast("high", 20.0)})[0]
        without = prioritize_insights([_insight("Revenue")])[0]
        assert with_fc.priority.forecast_effect > without.priority.forecast_effect
        assert with_fc.priority.score > without.priority.score

    def test_forecast_category_floor(self):
        p = prioritize_insights([_insight("Orders", category="forecast", magnitude_pct=5.0)])[0]
        assert p.priority.forecast_effect >= 60.0

    def test_no_forecast_zero_effect(self):
        p = prioritize_insights([_insight("Revenue", category="growth")])[0]
        assert p.priority.forecast_effect == 0.0

    def test_high_quality_forecast_beats_low(self):
        hi = prioritize_insights([_insight("A")], forecasts={"A": _forecast("high", 20.0)})[0]
        lo = prioritize_insights([_insight("A")], forecasts={"A": _forecast("low", 1.0)})[0]
        assert hi.priority.forecast_effect > lo.priority.forecast_effect


# ── Confidence factor ─────────────────────────────────────────────────────────

class TestConfidence:
    def test_confidence_scaled_to_100(self):
        p = prioritize_insights([_insight(confidence=0.8)])[0]
        assert p.priority.confidence == 80.0

    def test_higher_confidence_lifts_score(self):
        hi = prioritize_insights([_insight("A", confidence=0.95)])[0]
        lo = prioritize_insights([_insight("A", confidence=0.2)])[0]
        assert hi.priority.score > lo.priority.score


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
    def test_plan_carries_prioritized_insights(self):
        bundle = SimpleNamespace(
            findings=[], insights=[_insight("Revenue", severity="critical", magnitude_pct=30.0),
                                   _insight("Discount", severity="low", magnitude_pct=2.0, category="general")],
            forecasts={}, archetype_id="risk_alert", source_name="T")
        plan = build_analysis_plan("revenue", bundle, _model())
        assert len(plan.prioritized_insights) == 2
        assert plan.lead_insight().priority.rank == 1

    def test_lead_insight_is_most_important(self):
        ranking = _ranking(("Revenue", 95.0), ("Discount", 28.0))
        bundle = SimpleNamespace(
            findings=[],
            insights=[_insight("Discount", severity="medium", magnitude_pct=10.0, category="general"),
                      _insight("Revenue", severity="medium", magnitude_pct=10.0, category="general")],
            forecasts={}, archetype_id="steady_state", source_name="T")
        plan = build_analysis_plan("executive dashboard", bundle, _model(), ranking=ranking)
        assert plan.lead_insight().metric == "Revenue"

    def test_no_insights_empty_list(self):
        bundle = SimpleNamespace(findings=[], insights=[], forecasts={},
                                 archetype_id="steady_state", source_name="T")
        plan = build_analysis_plan("revenue", bundle, _model())
        assert plan.prioritized_insights == []
        assert plan.lead_insight() is None

    def test_no_bundle_empty_insights(self):
        plan = build_analysis_plan("revenue", None, _model())
        assert plan.prioritized_insights == []


# ── Question impact tie-break (saturation fix) ────────────────────────────────

class TestQuestionImpactTieBreak:
    def test_impact_populated_from_findings(self):
        f = SimpleNamespace(column="Revenue", kind="kpi_move", severity="negative",
                            score=88.0, magnitude_pct=-20.0)
        bundle = SimpleNamespace(findings=[f], insights=[], forecasts={},
                                 archetype_id="steady_state", source_name="T")
        plan = build_analysis_plan("revenue", bundle, _model())
        rev_q = [q for q in plan.business_questions if q.theme == "revenue"]
        assert any(q.impact > 0 for q in rev_q)

    def test_higher_impact_breaks_priority_tie(self):
        # Two saturated (priority 100) revenue questions: the one with stronger findings leads.
        strong = SimpleNamespace(column="Revenue", kind="kpi_move", severity="negative",
                                 score=95.0, magnitude_pct=-30.0)
        bundle = SimpleNamespace(findings=[strong], insights=[], forecasts={},
                                 archetype_id="steady_state", source_name="T")
        plan = build_analysis_plan("revenue growth", bundle, _model())
        ans = plan.answerable_questions()
        # all leading questions saturate at 100; verify ordering is by impact within ties
        tied = [q for q in ans if q.priority == ans[0].priority]
        impacts = [q.impact for q in tied]
        assert impacts == sorted(impacts, reverse=True)
