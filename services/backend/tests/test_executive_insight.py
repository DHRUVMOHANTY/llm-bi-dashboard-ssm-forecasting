"""
Phase 26 S2 — tests for ExecutiveInsight engine.

All tests use plain Python objects as Findings (duck-typed) so no heavy
dependencies are pulled in and the suite runs in < 1 s.
"""
from __future__ import annotations

import pytest

from enterprise_narrative.executive_insight import (
    ExecutiveInsight,
    _archetype_hints,
    _business_severity,
    _category,
    _format_value,
    _human,
    generate_insight,
    generate_insights,
)


# ── Finding stub ──────────────────────────────────────────────────────────────

class F:
    """Minimal duck-typed Finding."""
    def __init__(
        self,
        kind="kpi_move",
        column="Revenue",
        severity="positive",
        score=65.0,
        magnitude_pct=12.0,
        title="Revenue up 12%",
        detail="up 12%",
        signal_type=None,
        source=None,
        value_raw=None,
    ):
        self.kind = kind
        self.column = column
        self.severity = severity
        self.score = score
        self.magnitude_pct = magnitude_pct
        self.title = title
        self.detail = detail
        self.signal_type = signal_type
        self.source = source
        self.value_raw = value_raw


# ── ExecutiveInsight model ────────────────────────────────────────────────────

class TestExecutiveInsightModel:
    def test_is_pydantic(self):
        ins = ExecutiveInsight(
            metric="Revenue",
            observation="X",
            driver="Y",
            impact="Z",
            risk="R",
            opportunity="O",
            recommendation="Rec",
        )
        assert ins.severity == "medium"
        assert ins.confidence == 0.5
        assert ins.polarity == "neutral"

    def test_all_fields_serializable(self):
        ins = ExecutiveInsight(
            metric="Revenue",
            observation="X",
            driver="Y",
            impact="Z",
            risk="R",
            opportunity="O",
            recommendation="Rec",
        )
        data = ins.model_dump()
        assert "observation" in data
        assert "recommendation" in data
        assert "archetype_hints" in data


# ── generate_insight — positive KPI move ──────────────────────────────────────

class TestGenerateInsightPositiveKpi:
    def setup_method(self):
        self.finding = F(kind="kpi_move", severity="positive", score=65.0, magnitude_pct=12.0)
        self.ins = generate_insight(self.finding)

    def test_polarity_positive(self):
        assert self.ins.polarity == "positive"

    def test_severity_high(self):
        assert self.ins.severity == "high"

    def test_category_growth(self):
        assert self.ins.category == "growth"

    def test_observation_contains_pct(self):
        assert "12.0%" in self.ins.observation

    def test_observation_contains_grew(self):
        assert "grew" in self.ins.observation.lower()

    def test_recommendation_not_empty(self):
        assert len(self.ins.recommendation) > 20

    def test_archetype_hints_include_growth_story(self):
        assert "growth_story" in self.ins.archetype_hints

    def test_magnitude_pct_preserved(self):
        assert self.ins.magnitude_pct == 12.0

    def test_confidence_in_range(self):
        assert 0.0 <= self.ins.confidence <= 1.0


# ── generate_insight — negative KPI move ─────────────────────────────────────

class TestGenerateInsightNegativeKpi:
    def setup_method(self):
        self.finding = F(kind="kpi_move", severity="negative", score=72.0, magnitude_pct=-18.5)
        self.ins = generate_insight(self.finding)

    def test_polarity_negative(self):
        assert self.ins.polarity == "negative"

    def test_severity_critical(self):
        # score >= 70 + negative → critical
        assert self.ins.severity == "critical"

    def test_category_risk(self):
        assert self.ins.category == "risk"

    def test_observation_contains_declined(self):
        assert "declined" in self.ins.observation.lower()

    def test_observation_contains_pct(self):
        assert "18.5%" in self.ins.observation

    def test_recommendation_urgent_tone(self):
        rec = self.ins.recommendation.lower()
        assert any(w in rec for w in ("immediately", "initiate", "root-cause"))

    def test_risk_mentions_corrective_action(self):
        assert "corrective" in self.ins.risk.lower() or "deterioration" in self.ins.risk.lower()

    def test_archetype_hints_include_risk_alert(self):
        assert "risk_alert" in self.ins.archetype_hints


# ── generate_insight — small positive (low severity) ──────────────────────────

class TestGenerateInsightSmallPositive:
    def setup_method(self):
        self.ins = generate_insight(F(severity="positive", score=25.0, magnitude_pct=2.0))

    def test_severity_low(self):
        assert self.ins.severity == "low"

    def test_observation_contains_moderate_or_marginal(self):
        obs = self.ins.observation.lower()
        assert "marginal" in obs or "moderate" in obs

    def test_recommendation_maintain_trajectory(self):
        assert "maintain" in self.ins.recommendation.lower() or "stability" in self.ins.recommendation.lower()


# ── generate_insight — forecast kind ─────────────────────────────────────────

class TestGenerateInsightForecast:
    def _forecast_result(self, growth_pct=8.0, quality="high", conf=0.85,
                         scenario_worst=800.0, scenario_best=1200.0):
        from unittest.mock import MagicMock
        fc = MagicMock()
        fc.projected_growth_pct = growth_pct
        fc.quality_label = quality
        fc.confidence = conf
        fc.scenario_worst = scenario_worst
        fc.scenario_best = scenario_best
        fc.horizon = 12
        fc.grain = "month"
        return fc

    def test_forecast_positive_category(self):
        ins = generate_insight(
            F(kind="forecast", severity="info", score=55.0, magnitude_pct=8.0),
            forecast=self._forecast_result(),
        )
        assert ins.category == "forecast"

    def test_forecast_observation_contains_projected(self):
        ins = generate_insight(
            F(kind="forecast", severity="info", score=55.0, magnitude_pct=8.0),
            forecast=self._forecast_result(),
        )
        assert "projected" in ins.observation.lower() or "forecast" in ins.observation.lower()

    def test_forecast_driver_mentions_mamba(self):
        ins = generate_insight(
            F(kind="forecast", severity="info", score=55.0, magnitude_pct=8.0),
            forecast=self._forecast_result(),
        )
        assert "mamba" in ins.driver.lower()

    def test_forecast_recommendation_mentions_worst_case(self):
        ins = generate_insight(
            F(kind="forecast", severity="negative", score=55.0, magnitude_pct=-5.0),
            forecast=self._forecast_result(growth_pct=-5.0, scenario_worst=750.0),
        )
        rec = ins.recommendation.lower()
        assert "worst" in rec or "contingency" in rec or "$" in rec

    def test_forecast_confidence_from_forecast_result(self):
        ins = generate_insight(
            F(kind="forecast", severity="info", score=40.0, magnitude_pct=5.0),
            forecast=self._forecast_result(conf=0.91),
        )
        assert ins.confidence == 0.91

    def test_low_confidence_forecast_risk_warns(self):
        ins = generate_insight(
            F(kind="forecast", severity="info", score=30.0, magnitude_pct=3.0),
            forecast=self._forecast_result(quality="low", conf=0.3),
        )
        assert "low" in ins.risk.lower()


# ── generate_insight — correlation & seasonality ─────────────────────────────

class TestGenerateInsightContextual:
    def test_correlation_category_opportunity(self):
        ins = generate_insight(F(kind="correlation", severity="info", score=35.0, magnitude_pct=None))
        assert ins.category == "opportunity"

    def test_correlation_opportunity_mentions_both_dimensions(self):
        ins = generate_insight(F(kind="correlation", severity="info", score=35.0, magnitude_pct=None))
        assert "both" in ins.opportunity.lower()

    def test_seasonality_category_opportunity(self):
        ins = generate_insight(F(kind="seasonality", severity="info", score=25.0, magnitude_pct=None))
        assert ins.category == "opportunity"

    def test_seasonality_recommendation_mentions_adjustment(self):
        ins = generate_insight(F(kind="seasonality", severity="info", score=25.0, magnitude_pct=None))
        assert "seasonal" in ins.recommendation.lower()


# ── generate_insights (batch) ─────────────────────────────────────────────────

class TestGenerateInsights:
    def _findings(self):
        return [
            F(kind="kpi_move", column="Revenue", severity="positive", score=70.0, magnitude_pct=15.0),
            F(kind="kpi_move", column="Orders", severity="negative", score=55.0, magnitude_pct=-8.0),
            F(kind="forecast", column="Revenue", severity="info", score=45.0, magnitude_pct=10.0),  # dup
            F(kind="correlation", column="Customers", severity="info", score=30.0, magnitude_pct=None),
        ]

    def test_deduplicates_same_column(self):
        findings = self._findings()
        insights = generate_insights(findings)
        metrics = [i.metric for i in insights]
        assert metrics.count("Revenue") == 1

    def test_returns_all_unique_metrics(self):
        insights = generate_insights(self._findings())
        metrics = {i.metric for i in insights}
        assert metrics == {"Revenue", "Orders", "Customers"}

    def test_highest_score_wins_dedup(self):
        # Revenue has score=70 (kpi_move) vs score=45 (forecast) — kpi_move should win
        insights = generate_insights(self._findings())
        rev_insight = next(i for i in insights if i.metric == "Revenue")
        assert rev_insight.source_kind == "kpi_move"

    def test_sorted_critical_before_low(self):
        findings = [
            F(kind="kpi_move", column="A", severity="negative", score=75.0, magnitude_pct=-20.0),
            F(kind="kpi_move", column="B", severity="positive", score=25.0, magnitude_pct=2.0),
        ]
        insights = generate_insights(findings)
        assert insights[0].severity in ("critical", "high")
        assert insights[-1].severity in ("low", "medium")

    def test_empty_findings_returns_empty(self):
        assert generate_insights([]) == []


# ── Helpers ───────────────────────────────────────────────────────────────────

class TestHelpers:
    def test_human_camelcase(self):
        assert _human("unitPrice") == "Unit Price"

    def test_human_snake(self):
        assert _human("revenue_total") == "Revenue Total"

    def test_human_plain(self):
        assert _human("Revenue") == "Revenue"

    def test_business_severity_critical(self):
        assert _business_severity(75.0, "negative") == "critical"

    def test_business_severity_high(self):
        assert _business_severity(65.0, "positive") == "high"

    def test_business_severity_medium(self):
        assert _business_severity(40.0, "positive") == "medium"

    def test_business_severity_low(self):
        assert _business_severity(10.0, "neutral") == "low"

    def test_archetype_hints_positive_large(self):
        hints = _archetype_hints("positive", "kpi_move", 20.0)
        assert "growth_story" in hints

    def test_archetype_hints_negative_large(self):
        hints = _archetype_hints("negative", "kpi_move", -20.0)
        assert "risk_alert" in hints

    def test_archetype_hints_forecast(self):
        hints = _archetype_hints("positive", "forecast", None)
        assert "steady_state" in hints

    def test_format_value_currency(self):
        assert "$" in _format_value(1_500_000.0, "Revenue")

    def test_format_value_millions(self):
        assert "M" in _format_value(2_500_000.0, "Revenue")

    def test_format_value_thousands(self):
        result = _format_value(45_000.0, "Revenue")
        assert "K" in result or "M" in result

    def test_format_value_count(self):
        result = _format_value(1_200.0, "Order Count")
        assert "$" not in result
