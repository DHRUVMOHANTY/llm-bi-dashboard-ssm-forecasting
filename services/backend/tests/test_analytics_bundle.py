"""
Phase 26 S4 — tests for AnalyticsBundle / build_analytics_bundle.

Uses real ExecutiveInsight (S2) and NarrativeArc (S3) via the factory; no mocks
needed. Findings are duck-typed SimpleNamespace objects matching generate_insights()'s
getattr access pattern.

Run: pytest tests/test_analytics_bundle.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from enterprise_narrative.analytics_bundle import AnalyticsBundle, build_analytics_bundle
from enterprise_narrative.executive_insight import ExecutiveInsight
from enterprise_narrative.narrative_arc import NarrativeArc


# ── Fixture helpers ───────────────────────────────────────────────────────────

def _finding(
    column: str = "Revenue",
    kind: str = "kpi_move",
    severity: str = "positive",
    score: float = 60.0,
    magnitude_pct: float | None = 12.0,
) -> SimpleNamespace:
    """Minimal duck-typed Finding compatible with generate_insights()."""
    return SimpleNamespace(
        column=column,
        kind=kind,
        severity=severity,
        score=score,
        magnitude_pct=magnitude_pct,
    )


def _neg_finding(column: str = "Margin", score: float = 70.0) -> SimpleNamespace:
    return _finding(column=column, kind="kpi_move", severity="negative",
                    score=score, magnitude_pct=-18.0)


def _forecast_finding(column: str = "Orders") -> SimpleNamespace:
    return _finding(column=column, kind="forecast", severity="info",
                    score=50.0, magnitude_pct=8.0)


# ── AnalyticsBundle model ─────────────────────────────────────────────────────

class TestAnalyticsBundleModel:
    """Direct model construction — validates field shapes and defaults."""

    def _minimal_arc(self) -> NarrativeArc:
        from enterprise_narrative.narrative_arc import build_arc
        return build_arc([], "steady_state")

    def test_archetype_id_stored(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="growth_story", arc=arc)
        assert b.archetype_id == "growth_story"

    def test_findings_default_empty(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="risk_alert", arc=arc)
        assert b.findings == []

    def test_insights_default_empty(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="steady_state", arc=arc)
        assert b.insights == []

    def test_forecasts_default_empty(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="turnaround", arc=arc)
        assert b.forecasts == {}

    def test_quality_default_none(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="opportunity", arc=arc)
        assert b.quality is None

    def test_source_name_default_empty(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="growth_story", arc=arc)
        assert b.source_name == ""

    def test_generated_at_is_iso_string(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="growth_story", arc=arc)
        # Should parse as an ISO datetime without raising
        from datetime import datetime
        datetime.fromisoformat(b.generated_at.replace("Z", "+00:00"))

    def test_arc_properties_accessible(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="steady_state", arc=arc)
        assert b.arc.situation.act_id == "situation"
        assert b.arc.complication.act_id == "complication"
        assert b.arc.resolution.act_id == "resolution"

    def test_serializable(self):
        arc = self._minimal_arc()
        b = AnalyticsBundle(archetype_id="growth_story", arc=arc)
        data = b.model_dump()
        assert "archetype_id" in data
        assert "arc" in data
        assert "insights" in data


# ── build_analytics_bundle — empty findings ───────────────────────────────────

class TestBuildAnalyticsBundleEmpty:
    def test_returns_bundle(self):
        b = build_analytics_bundle([], "growth_story")
        assert isinstance(b, AnalyticsBundle)

    def test_empty_insights_when_no_findings(self):
        b = build_analytics_bundle([], "risk_alert")
        assert b.insights == []

    def test_arc_has_three_acts(self):
        b = build_analytics_bundle([], "turnaround")
        assert len(b.arc.acts) == 3

    def test_archetype_id_matches(self):
        b = build_analytics_bundle([], "opportunity")
        assert b.archetype_id == "opportunity"


# ── build_analytics_bundle — with findings ────────────────────────────────────

class TestBuildAnalyticsBundleWithFindings:
    def _findings(self):
        return [
            _finding("Revenue", severity="positive", score=65.0, magnitude_pct=14.0),
            _neg_finding("Margin", score=72.0),
            _forecast_finding("Customers"),
        ]

    def test_insights_derived_from_findings(self):
        b = build_analytics_bundle(self._findings(), "growth_story")
        assert len(b.insights) > 0
        assert all(isinstance(i, ExecutiveInsight) for i in b.insights)

    def test_findings_stored_on_bundle(self):
        findings = self._findings()
        b = build_analytics_bundle(findings, "growth_story")
        assert len(b.findings) == len(findings)

    def test_arc_total_insights_matches_bundle(self):
        b = build_analytics_bundle(self._findings(), "growth_story")
        arc_total = sum(len(act.insights) for act in b.arc.acts)
        assert arc_total == len(b.insights)

    def test_one_insight_per_metric(self):
        b = build_analytics_bundle(self._findings(), "risk_alert")
        metrics = [i.metric for act in b.arc.acts for i in act.insights]
        assert len(metrics) == len(set(metrics)), "Each metric must appear in exactly one act"

    def test_growth_story_positives_in_situation(self):
        b = build_analytics_bundle(self._findings(), "growth_story")
        situation_polarities = [i.polarity for i in b.arc.situation.insights]
        assert "positive" in situation_polarities

    def test_risk_alert_negatives_in_complication(self):
        b = build_analytics_bundle(self._findings(), "risk_alert")
        complication_polarities = [i.polarity for i in b.arc.complication.insights]
        assert all(p == "negative" for p in complication_polarities) or len(complication_polarities) == 0


# ── Integration: forecasts, quality, source_name ────────────────────────────

class TestBundleIntegration:
    def test_forecasts_carried_through(self):
        fake_forecast = object()  # opaque object — the bundle carries it as-is
        b = build_analytics_bundle(
            [_finding("Revenue")],
            "growth_story",
            forecasts={"Revenue": fake_forecast},
        )
        assert b.forecasts.get("Revenue") is fake_forecast

    def test_quality_carried_through(self):
        mock_quality = {"score": 0.88, "label": "good"}
        b = build_analytics_bundle(
            [_finding("Revenue")],
            "growth_story",
            quality=mock_quality,
        )
        assert b.quality == mock_quality

    def test_source_name_stored(self):
        b = build_analytics_bundle(
            [_finding("Revenue")],
            "steady_state",
            source_name="Northwind",
        )
        assert b.source_name == "Northwind"

    def test_archetype_title_override(self):
        b = build_analytics_bundle(
            [_finding("Revenue")],
            "growth_story",
            archetype_title="Q2 Board Review",
        )
        assert b.arc.title == "Q2 Board Review"

    def test_none_forecasts_defaults_to_empty(self):
        b = build_analytics_bundle([_finding("Revenue")], "growth_story", forecasts=None)
        assert b.forecasts == {}
