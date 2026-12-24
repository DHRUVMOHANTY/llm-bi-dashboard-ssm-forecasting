"""
Phase 26 S5 — tests for upgraded prose templates in ExecutiveInsight.

Verifies:
  - archetype_id threading: growth_story / risk_alert / turnaround produce distinct prose
  - no hedging: "could" absent from large-negative impact and risk
  - magnitude embedded in driver / recommendation (not just observation)
  - forward framing: time-bound deliverables in large-negative recommendations
  - backward-compat: archetype_id=None still produces valid, test-passing prose

Run: pytest tests/test_prose_templates.py -q
"""
from __future__ import annotations

import pytest

from enterprise_narrative.executive_insight import (
    generate_insight,
    generate_insights,
)


# ── Finding stub ──────────────────────────────────────────────────────────────

class F:
    def __init__(
        self,
        column: str = "Revenue",
        kind: str = "kpi_move",
        severity: str = "positive",
        score: float = 65.0,
        magnitude_pct: float | None = 12.0,
    ):
        self.column = column
        self.kind = kind
        self.severity = severity
        self.score = score
        self.magnitude_pct = magnitude_pct


# ── Archetype-aware prose (S5 core) ──────────────────────────────────────────

class TestArchetypeAwareProse:
    def test_driver_growth_story_embeds_magnitude_and_acceleration(self):
        ins = generate_insight(F(magnitude_pct=15.0, severity="positive"),
                               archetype_id="growth_story")
        assert "15.0%" in ins.driver
        assert any(w in ins.driver.lower() for w in ("accelerating", "accelerate", "compound", "lever"))

    def test_driver_risk_alert_positive_warns_margin(self):
        ins = generate_insight(F(magnitude_pct=12.0, severity="positive"),
                               archetype_id="risk_alert")
        assert any(w in ins.driver.lower() for w in ("margin", "unit economics", "masking"))

    def test_driver_default_embeds_magnitude(self):
        ins = generate_insight(F(magnitude_pct=14.0, severity="positive"))
        assert "14.0%" in ins.driver

    def test_driver_negative_risk_alert_mentions_contraction(self):
        ins = generate_insight(F(magnitude_pct=-12.0, severity="negative"),
                               archetype_id="risk_alert")
        assert "contraction" in ins.driver.lower()

    def test_driver_negative_turnaround_mentions_root_cause(self):
        ins = generate_insight(F(magnitude_pct=-10.0, severity="negative"),
                               archetype_id="turnaround")
        assert "root-cause" in ins.driver.lower()

    def test_growth_story_driver_differs_from_risk_alert(self):
        f_pos = F(column="Revenue", magnitude_pct=18.0, severity="positive")
        d_growth = generate_insight(f_pos, archetype_id="growth_story").driver
        d_risk = generate_insight(f_pos, archetype_id="risk_alert").driver
        assert d_growth != d_risk

    def test_observation_growth_story_uses_accelerating(self):
        ins = generate_insight(F(magnitude_pct=18.0, severity="positive"),
                               archetype_id="growth_story")
        assert "accelerating" in ins.observation.lower()

    def test_observation_risk_alert_negative_signals_pressure(self):
        ins = generate_insight(F(magnitude_pct=-15.0, severity="negative"),
                               archetype_id="risk_alert")
        assert "structural pressure" in ins.observation.lower()

    def test_recommendation_growth_story_commissions_capacity(self):
        ins = generate_insight(F(magnitude_pct=18.0, severity="positive", score=68.0),
                               archetype_id="growth_story")
        assert any(w in ins.recommendation.lower() for w in ("capacity", "sustain", "double"))

    def test_recommendation_growth_story_differs_from_default(self):
        f_pos = F(column="Revenue", magnitude_pct=20.0, severity="positive", score=70.0)
        rec_growth = generate_insight(f_pos, archetype_id="growth_story").recommendation
        rec_default = generate_insight(f_pos, archetype_id=None).recommendation
        assert rec_growth != rec_default


# ── No hedging ────────────────────────────────────────────────────────────────

class TestNoHedging:
    def test_impact_large_negative_no_could(self):
        ins = generate_insight(F(magnitude_pct=-20.0, severity="negative", score=72.0))
        assert "could" not in ins.impact.lower()

    def test_risk_large_negative_no_could(self):
        ins = generate_insight(F(magnitude_pct=-20.0, severity="negative", score=72.0))
        assert "could" not in ins.risk.lower()

    def test_risk_large_negative_keeps_deterioration(self):
        ins = generate_insight(F(magnitude_pct=-20.0, severity="negative", score=72.0))
        assert "corrective" in ins.risk.lower() or "deterioration" in ins.risk.lower()

    def test_impact_medium_negative_no_could(self):
        ins = generate_insight(F(magnitude_pct=-8.0, severity="negative", score=50.0))
        assert "could" not in ins.impact.lower()


# ── Quantified claims in multiple components ──────────────────────────────────

class TestQuantifiedClaims:
    def test_impact_large_positive_outperform(self):
        ins = generate_insight(F(magnitude_pct=18.0, severity="positive", score=65.0))
        assert any(w in ins.impact.lower() for w in ("outperform", "targets", "upside"))

    def test_impact_large_negative_material_pressure(self):
        ins = generate_insight(F(magnitude_pct=-18.0, severity="negative", score=72.0))
        assert any(w in ins.impact.lower() for w in ("material", "pressure", "headwinds"))

    def test_driver_negative_default_embeds_pct(self):
        ins = generate_insight(F(magnitude_pct=-12.0, severity="negative"))
        assert "12.0%" in ins.driver

    def test_recommendation_large_negative_embeds_pct(self):
        ins = generate_insight(F(magnitude_pct=-20.0, severity="negative", score=72.0))
        assert "20.0%" in ins.recommendation


# ── Forward framing in recommendations ───────────────────────────────────────

class TestForwardFraming:
    def test_recommendation_large_negative_has_timeline(self):
        ins = generate_insight(F(magnitude_pct=-20.0, severity="negative", score=72.0))
        rec = ins.recommendation.lower()
        assert any(w in rec for w in ("90-day", "turnaround", "leadership review"))

    def test_recommendation_medium_negative_milestones(self):
        ins = generate_insight(F(magnitude_pct=-8.0, severity="negative", score=55.0))
        rec = ins.recommendation.lower()
        assert any(w in rec for w in ("milestone", "planning cycle", "root-cause", "leadership"))

    def test_recommendation_small_positive_stability_window(self):
        ins = generate_insight(F(magnitude_pct=2.0, severity="positive", score=25.0))
        rec = ins.recommendation.lower()
        assert "maintain" in rec or "stability" in rec


# ── generate_insights archetype_id threading ─────────────────────────────────

class TestGenerateInsightsArchetypeId:
    def test_accepts_archetype_id_kwarg(self):
        findings = [F(column="Revenue", magnitude_pct=15.0, severity="positive", score=70.0)]
        insights = generate_insights(findings, archetype_id="growth_story")
        assert len(insights) == 1

    def test_growth_story_driver_differs_from_risk_alert_in_batch(self):
        findings = [F(column="Revenue", magnitude_pct=18.0, severity="positive", score=70.0)]
        growth = generate_insights(findings, archetype_id="growth_story")
        risk = generate_insights(findings, archetype_id="risk_alert")
        assert growth[0].driver != risk[0].driver

    def test_none_archetype_produces_valid_insights(self):
        findings = [F(column="Revenue", magnitude_pct=12.0, severity="positive", score=65.0)]
        insights = generate_insights(findings, archetype_id=None)
        assert len(insights[0].observation) > 20
        assert len(insights[0].driver) > 20
        assert len(insights[0].recommendation) > 20


# ── Backward compat: existing test assertions still hold ─────────────────────

class TestBackwardCompat:
    def test_correlation_opportunity_both(self):
        ins = generate_insight(F(kind="correlation", severity="info", score=35.0, magnitude_pct=None))
        assert "both" in ins.opportunity.lower()

    def test_seasonality_recommendation_seasonal(self):
        ins = generate_insight(F(kind="seasonality", severity="info", score=25.0, magnitude_pct=None))
        assert "seasonal" in ins.recommendation.lower()

    def test_observation_positive_grew_pct(self):
        ins = generate_insight(F(magnitude_pct=12.0, severity="positive"))
        assert "grew" in ins.observation.lower()
        assert "12.0%" in ins.observation

    def test_observation_negative_declined_pct(self):
        ins = generate_insight(F(magnitude_pct=-18.5, severity="negative", score=72.0))
        assert "declined" in ins.observation.lower()
        assert "18.5%" in ins.observation

    def test_recommendation_large_negative_initiate_immediately(self):
        ins = generate_insight(F(magnitude_pct=-18.5, severity="negative", score=72.0))
        rec = ins.recommendation.lower()
        assert any(w in rec for w in ("immediately", "initiate", "root-cause"))
