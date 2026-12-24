"""
Phase 26 S6 — tests for ForecastNarrative.

Verifies:
  - model structure and field presence
  - headline archetype-aware tone (growth_story / risk_alert / turnaround)
  - base / best / worst scenario prose with formatted values
  - confidence statements (high / moderate / low + risk_alert stress-test variant)
  - batch build_forecast_narratives (keying, non-renderable, archetype forwarding)
  - AnalyticsBundle.forecast_narratives populated by build_analytics_bundle

Run: pytest tests/test_forecast_narrative.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from enterprise_narrative.forecast_orchestrator import ForecastResult
from enterprise_narrative.forecast_narrative import (
    ForecastNarrative,
    build_forecast_narrative,
    build_forecast_narratives,
)


# ── Fixture helpers ───────────────────────────────────────────────────────────

def _fr(
    measure: str = "Revenue",
    growth_pct: float | None = 10.0,
    proj_val: float | None = 1_100_000.0,
    quality_label: str = "high",
    history_points: int = 18,
    renderable: bool = True,
    scenario_best: float | None = 1_300_000.0,
    scenario_worst: float | None = 900_000.0,
) -> ForecastResult:
    return ForecastResult(
        measure=measure,
        horizon=12,
        grain="month",
        projected_value=proj_val,
        projected_growth_pct=growth_pct,
        confidence=0.80,
        quality_label=quality_label,
        history_points=history_points,
        renderable=renderable,
        scenario_best=scenario_best,
        scenario_worst=scenario_worst,
    )


def _unavail(measure: str = "Orders") -> ForecastResult:
    return ForecastResult(measure=measure, horizon=12, grain="month", renderable=False)


# ── Model structure ───────────────────────────────────────────────────────────

class TestForecastNarrativeModel:
    def test_model_has_required_fields(self):
        n = build_forecast_narrative(_fr())
        for f in ("metric", "headline", "base_case", "best_case",
                  "worst_case", "confidence_statement", "renderable"):
            assert hasattr(n, f), f"missing field: {f}"

    def test_renderable_true_for_good_result(self):
        assert build_forecast_narrative(_fr()).renderable is True

    def test_renderable_false_for_unavailable(self):
        assert build_forecast_narrative(_unavail()).renderable is False

    def test_non_renderable_all_prose_fields_populated(self):
        n = build_forecast_narrative(_unavail())
        for f in ("headline", "base_case", "best_case", "worst_case", "confidence_statement"):
            assert len(getattr(n, f)) > 10, f"field {f!r} too short"

    def test_archetype_id_stored(self):
        n = build_forecast_narrative(_fr(), archetype_id="growth_story")
        assert n.archetype_id == "growth_story"

    def test_metric_name_matches_result(self):
        assert build_forecast_narrative(_fr(measure="Orders")).metric == "Orders"


# ── Headline generation ───────────────────────────────────────────────────────

class TestHeadlineGeneration:
    def test_positive_headline_contains_grow_and_pct(self):
        n = build_forecast_narrative(_fr(growth_pct=8.5))
        assert "grow" in n.headline.lower()
        assert "8.5%" in n.headline

    def test_negative_headline_contains_decline_and_pct(self):
        n = build_forecast_narrative(_fr(growth_pct=-12.0))
        assert "decline" in n.headline.lower()
        assert "12.0%" in n.headline

    def test_growth_story_headline_sustains_momentum(self):
        n = build_forecast_narrative(_fr(growth_pct=8.0), archetype_id="growth_story")
        assert any(w in n.headline.lower() for w in ("momentum", "sustaining", "on track"))

    def test_risk_alert_positive_headline_qualifies_assumption(self):
        n = build_forecast_narrative(_fr(growth_pct=5.0), archetype_id="risk_alert")
        assert any(w in n.headline.lower() for w in ("assumes", "disruption", "momentum holds"))

    def test_turnaround_negative_headline_mentions_reversal(self):
        n = build_forecast_narrative(_fr(growth_pct=-10.0), archetype_id="turnaround")
        assert any(w in n.headline.lower() for w in ("reverse", "turnaround", "must"))

    def test_none_growth_pct_produces_valid_headline(self):
        n = build_forecast_narrative(_fr(growth_pct=None, renderable=True))
        assert len(n.headline) > 10
        assert "Revenue" in n.headline


# ── Scenario prose blocks ─────────────────────────────────────────────────────

class TestScenarioProse:
    def test_best_case_contains_scenario_best_value(self):
        n = build_forecast_narrative(_fr(measure="Revenue", scenario_best=1_300_000.0))
        assert "$1.3M" in n.best_case

    def test_worst_case_contains_scenario_worst_value(self):
        n = build_forecast_narrative(_fr(measure="Revenue", scenario_worst=900_000.0))
        assert "$900K" in n.worst_case

    def test_base_case_references_growth(self):
        n = build_forecast_narrative(_fr(growth_pct=10.0))
        assert any(w in n.base_case.lower() for w in ("growth", "grow", "projection", "projected"))

    def test_risk_alert_worst_case_mentions_contingency(self):
        n = build_forecast_narrative(_fr(), archetype_id="risk_alert")
        assert any(w in n.worst_case.lower() for w in ("contingency", "stress-test", "commitments"))

    def test_growth_story_best_case_mentions_outperformance(self):
        n = build_forecast_narrative(_fr(), archetype_id="growth_story")
        assert any(w in n.best_case.lower() for w in ("outperformance", "capacity", "investment", "expansion"))

    def test_turnaround_best_case_negative_mentions_recovery(self):
        n = build_forecast_narrative(_fr(growth_pct=-10.0), archetype_id="turnaround")
        assert "recovery" in n.best_case.lower()

    def test_no_scenario_data_fallback_prose(self):
        n = build_forecast_narrative(_fr(scenario_best=None, scenario_worst=None))
        assert any(w in n.best_case.lower() for w in ("unavailable", "upper bound"))
        assert any(w in n.worst_case.lower() for w in ("unavailable", "lower bound"))

    def test_base_case_negative_not_truncated(self):
        n = build_forecast_narrative(_fr(growth_pct=-15.0))
        assert "decline" in n.base_case.lower() or "reduction" in n.base_case.lower() or "base-case" in n.base_case.lower()


# ── Confidence statements ─────────────────────────────────────────────────────

class TestConfidenceStatements:
    def test_high_confidence_says_high(self):
        n = build_forecast_narrative(_fr(quality_label="high", history_points=18))
        assert "high" in n.confidence_statement.lower()

    def test_moderate_confidence_says_moderate(self):
        n = build_forecast_narrative(_fr(quality_label="moderate", history_points=8))
        assert "moderate" in n.confidence_statement.lower()

    def test_low_confidence_directional_only(self):
        n = build_forecast_narrative(_fr(quality_label="low", history_points=3))
        stmt = n.confidence_statement.lower()
        assert any(w in stmt for w in ("directional", "low", "not"))

    def test_risk_alert_moderate_mentions_stress_test_or_anchors(self):
        n = build_forecast_narrative(_fr(quality_label="moderate"), archetype_id="risk_alert")
        stmt = n.confidence_statement.lower()
        assert any(w in stmt for w in ("stress-test", "anchors", "targets"))

    def test_high_confidence_history_count_included(self):
        n = build_forecast_narrative(_fr(quality_label="high", history_points=18))
        assert "18 period" in n.confidence_statement


# ── batch build_forecast_narratives ──────────────────────────────────────────

class TestBuildForecastNarratives:
    def test_produces_dict_keyed_by_metric(self):
        forecasts = {"Revenue": _fr("Revenue"), "Orders": _fr("Orders", growth_pct=5.0)}
        result = build_forecast_narratives(forecasts)
        assert set(result.keys()) == {"Revenue", "Orders"}
        assert all(isinstance(v, ForecastNarrative) for v in result.values())

    def test_non_renderable_still_produces_narrative(self):
        forecasts = {"Revenue": _fr(), "Orders": _unavail("Orders")}
        result = build_forecast_narratives(forecasts)
        assert "Orders" in result
        assert result["Orders"].renderable is False

    def test_archetype_id_forwarded_to_all(self):
        forecasts = {"Revenue": _fr(), "Orders": _fr("Orders")}
        result = build_forecast_narratives(forecasts, archetype_id="growth_story")
        assert all(v.archetype_id == "growth_story" for v in result.values())

    def test_empty_forecasts_returns_empty_dict(self):
        assert build_forecast_narratives({}) == {}

    def test_none_archetype_produces_valid_narratives(self):
        result = build_forecast_narratives({"Revenue": _fr()}, archetype_id=None)
        n = result["Revenue"]
        assert n.renderable is True
        assert n.archetype_id is None


# ── AnalyticsBundle integration ───────────────────────────────────────────────

class TestAnalyticsBundleIntegration:
    def _findings(self):
        return [SimpleNamespace(
            column="Revenue", kind="kpi_move", severity="positive",
            score=65.0, magnitude_pct=12.0,
        )]

    def test_bundle_has_forecast_narratives_field(self):
        from enterprise_narrative.analytics_bundle import build_analytics_bundle
        b = build_analytics_bundle(
            self._findings(), "growth_story", forecasts={"Revenue": _fr()}
        )
        assert hasattr(b, "forecast_narratives")

    def test_forecast_narrative_keys_match_forecasts(self):
        from enterprise_narrative.analytics_bundle import build_analytics_bundle
        forecasts = {"Revenue": _fr(), "Orders": _fr("Orders", growth_pct=5.0)}
        b = build_analytics_bundle(self._findings(), "growth_story", forecasts=forecasts)
        assert set(b.forecast_narratives.keys()) == set(forecasts.keys())

    def test_narrative_archetype_matches_bundle(self):
        from enterprise_narrative.analytics_bundle import build_analytics_bundle
        b = build_analytics_bundle(
            self._findings(), "risk_alert", forecasts={"Revenue": _fr()}
        )
        for narr in b.forecast_narratives.values():
            assert narr.archetype_id == "risk_alert"

    def test_empty_forecasts_yields_empty_forecast_narratives(self):
        from enterprise_narrative.analytics_bundle import build_analytics_bundle
        b = build_analytics_bundle(self._findings(), "steady_state")
        assert b.forecast_narratives == {}
