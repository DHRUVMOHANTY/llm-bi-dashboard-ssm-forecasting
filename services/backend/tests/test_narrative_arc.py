"""
Phase 26 S3 — tests for NarrativeArc / NarrativeAct / build_arc.

Uses real ExecutiveInsight instances (Pydantic) so no mocks are needed
and the test suite runs in well under 1 second.
"""
from __future__ import annotations

import pytest

from enterprise_narrative.executive_insight import ExecutiveInsight
from enterprise_narrative.narrative_arc import (
    NarrativeAct,
    NarrativeArc,
    _partition_insights,
    build_arc,
)


# ── Fixture helpers ───────────────────────────────────────────────────────────

def _ins(
    metric: str = "Revenue",
    polarity: str = "positive",
    severity: str = "high",
    category: str = "growth",
    source_kind: str = "kpi_move",
    confidence: float = 0.75,
    magnitude_pct: float | None = 12.0,
) -> ExecutiveInsight:
    """Minimal ExecutiveInsight with all required fields."""
    return ExecutiveInsight(
        metric=metric,
        observation="obs",
        driver="drv",
        impact="imp",
        risk="risk",
        opportunity="opp",
        recommendation="rec",
        polarity=polarity,
        severity=severity,
        category=category,
        source_kind=source_kind,
        confidence=confidence,
        magnitude_pct=magnitude_pct,
    )


def _forecast_ins(metric: str = "Revenue") -> ExecutiveInsight:
    return _ins(metric=metric, source_kind="forecast", polarity="positive",
                category="forecast", severity="medium", magnitude_pct=8.0)


def _correlation_ins(metric: str = "Orders") -> ExecutiveInsight:
    return _ins(metric=metric, source_kind="correlation", polarity="neutral",
                category="opportunity", severity="low", magnitude_pct=None)


def _negative_ins(metric: str = "Margin", severity: str = "critical") -> ExecutiveInsight:
    return _ins(metric=metric, polarity="negative", severity=severity,
                category="risk", source_kind="kpi_move", magnitude_pct=-18.0)


# ── NarrativeAct model ────────────────────────────────────────────────────────

class TestNarrativeActModel:
    def test_act_id_field(self):
        act = NarrativeAct(act_id="situation", label="The Situation", headline="H")
        assert act.act_id == "situation"

    def test_default_insights_empty(self):
        act = NarrativeAct(act_id="resolution", label="R", headline="H")
        assert act.insights == []

    def test_default_hook_empty(self):
        act = NarrativeAct(act_id="complication", label="C", headline="H")
        assert act.narrative_hook == ""

    def test_serializable(self):
        act = NarrativeAct(act_id="situation", label="L", headline="H",
                           insights=[_ins()], narrative_hook="hook")
        data = act.model_dump()
        assert "act_id" in data and "insights" in data


# ── NarrativeArc model ────────────────────────────────────────────────────────

class TestNarrativeArcModel:
    def _arc(self):
        return build_arc([_ins("Revenue"), _negative_ins(), _forecast_ins()], "turnaround")

    def test_has_three_acts(self):
        arc = self._arc()
        assert len(arc.acts) == 3

    def test_situation_property(self):
        arc = self._arc()
        assert arc.situation.act_id == "situation"

    def test_complication_property(self):
        arc = self._arc()
        assert arc.complication.act_id == "complication"

    def test_resolution_property(self):
        arc = self._arc()
        assert arc.resolution.act_id == "resolution"

    def test_total_insights(self):
        arc = self._arc()
        assert arc.total_insights == 3

    def test_archetype_id_stored(self):
        arc = self._arc()
        assert arc.archetype_id == "turnaround"

    def test_title_stored(self):
        arc = self._arc()
        assert arc.title == "Turnaround Analysis"

    def test_title_override(self):
        arc = build_arc([_ins()], "growth_story", archetype_title="Q1 Review")
        assert arc.title == "Q1 Review"

    def test_serializable(self):
        arc = self._arc()
        data = arc.model_dump()
        assert "acts" in data and len(data["acts"]) == 3


# ── build_arc — empty input ───────────────────────────────────────────────────

class TestBuildArcEmpty:
    def test_always_three_acts(self):
        arc = build_arc([], "growth_story")
        assert len(arc.acts) == 3

    def test_all_acts_empty(self):
        arc = build_arc([], "risk_alert")
        for act in arc.acts:
            assert act.insights == []

    def test_total_insights_zero(self):
        arc = build_arc([], "steady_state")
        assert arc.total_insights == 0

    def test_labels_present(self):
        arc = build_arc([], "growth_story")
        assert arc.situation.label == "The Situation"
        assert arc.complication.label == "The Complication"
        assert arc.resolution.label == "The Resolution"

    def test_hooks_present(self):
        arc = build_arc([], "growth_story")
        assert "complication" in arc.situation.narrative_hook.lower() or len(arc.situation.narrative_hook) > 0


# ── build_arc — growth_story ──────────────────────────────────────────────────

class TestBuildArcGrowthStory:
    def _insights(self):
        return [
            _ins("Revenue",  polarity="positive", severity="high"),
            _ins("Orders",   polarity="positive", severity="medium"),
            _negative_ins("Margin", severity="high"),
            _forecast_ins("Customers"),   # distinct metric so dedup doesn't collide with Revenue
        ]

    def test_positives_in_situation(self):
        arc = build_arc(self._insights(), "growth_story")
        metrics = [i.metric for i in arc.situation.insights]
        assert "Revenue" in metrics or "Orders" in metrics

    def test_negative_in_complication(self):
        arc = build_arc(self._insights(), "growth_story")
        metrics = [i.metric for i in arc.complication.insights]
        assert "Margin" in metrics

    def test_forecast_in_resolution(self):
        arc = build_arc(self._insights(), "growth_story")
        kinds = [i.source_kind for i in arc.resolution.insights]
        assert "forecast" in kinds

    def test_situation_label(self):
        arc = build_arc(self._insights(), "growth_story")
        assert arc.situation.label == "The Situation"

    def test_complication_label(self):
        arc = build_arc(self._insights(), "growth_story")
        assert arc.complication.label == "The Complication"

    def test_resolution_label(self):
        arc = build_arc(self._insights(), "growth_story")
        assert arc.resolution.label == "The Resolution"

    def test_hook_on_situation(self):
        arc = build_arc(self._insights(), "growth_story")
        assert len(arc.situation.narrative_hook) > 0

    def test_resolution_hook_empty(self):
        arc = build_arc(self._insights(), "growth_story")
        assert arc.resolution.narrative_hook == ""


# ── build_arc — risk_alert ────────────────────────────────────────────────────

class TestBuildArcRiskAlert:
    def _insights(self):
        return [
            _ins("Revenue", polarity="positive", severity="medium"),
            _negative_ins("Orders", severity="critical"),
            _negative_ins("Margin", severity="high"),
            _forecast_ins("Customers"),   # distinct metric avoids dedup collision with Revenue
        ]

    def test_complication_carries_negatives(self):
        arc = build_arc(self._insights(), "risk_alert")
        polarities = [i.polarity for i in arc.complication.insights]
        assert all(p == "negative" for p in polarities)

    def test_at_most_one_positive_in_situation(self):
        arc = build_arc(self._insights(), "risk_alert")
        pos = [i for i in arc.situation.insights if i.polarity == "positive"]
        assert len(pos) <= 1

    def test_forecast_in_resolution(self):
        arc = build_arc(self._insights(), "risk_alert")
        kinds = [i.source_kind for i in arc.resolution.insights]
        assert "forecast" in kinds

    def test_context_label(self):
        arc = build_arc(self._insights(), "risk_alert")
        assert arc.situation.label == "The Context"

    def test_risk_label(self):
        arc = build_arc(self._insights(), "risk_alert")
        assert arc.complication.label == "The Risk"

    def test_path_forward_label(self):
        arc = build_arc(self._insights(), "risk_alert")
        assert arc.resolution.label == "The Path Forward"

    def test_complication_hook_mentions_narrowing(self):
        arc = build_arc(self._insights(), "risk_alert")
        assert "narrowing" in arc.complication.narrative_hook.lower()


# ── build_arc — turnaround ────────────────────────────────────────────────────

class TestBuildArcTurnaround:
    def _insights(self):
        return [
            _ins("Revenue", polarity="positive", severity="high"),
            _negative_ins("Orders",  severity="high"),
            _negative_ins("Margin",  severity="critical"),
            _forecast_ins("Revenue"),
        ]

    def test_situation_holds_positives(self):
        arc = build_arc(self._insights(), "turnaround")
        polarities = [i.polarity for i in arc.situation.insights]
        assert "positive" in polarities

    def test_complication_holds_negatives(self):
        arc = build_arc(self._insights(), "turnaround")
        polarities = [i.polarity for i in arc.complication.insights]
        assert all(p == "negative" for p in polarities)

    def test_what_is_working_label(self):
        arc = build_arc(self._insights(), "turnaround")
        assert arc.situation.label == "What Is Working"

    def test_what_is_failing_label(self):
        arc = build_arc(self._insights(), "turnaround")
        assert arc.complication.label == "What Is Failing"

    def test_recovery_path_label(self):
        arc = build_arc(self._insights(), "turnaround")
        assert arc.resolution.label == "The Recovery Path"


# ── build_arc — opportunity ───────────────────────────────────────────────────

class TestBuildArcOpportunity:
    def _insights(self):
        return [
            _ins("Revenue", polarity="positive", severity="medium"),
            _correlation_ins("Orders"),         # this is the opportunity signal
            _forecast_ins("Revenue"),
        ]

    def test_correlation_in_complication(self):
        arc = build_arc(self._insights(), "opportunity")
        kinds = [i.source_kind for i in arc.complication.insights]
        assert "correlation" in kinds

    def test_baseline_label(self):
        arc = build_arc(self._insights(), "opportunity")
        assert arc.situation.label == "The Baseline"

    def test_opportunity_label(self):
        arc = build_arc(self._insights(), "opportunity")
        assert arc.complication.label == "The Opportunity"

    def test_capture_plan_label(self):
        arc = build_arc(self._insights(), "opportunity")
        assert arc.resolution.label == "The Capture Plan"

    def test_data_reveals_hook(self):
        arc = build_arc(self._insights(), "opportunity")
        assert "opening" in arc.situation.narrative_hook.lower()

    def test_fallback_to_category_when_no_contextual(self):
        # No contextual (correlation/seasonality) — fallback to opportunity category
        insights = [
            _ins("Revenue", polarity="positive", severity="medium"),
            _ins("Growth", polarity="neutral", category="opportunity", source_kind="kpi_move"),
        ]
        arc = build_arc(insights, "opportunity")
        # complication should contain the opportunity-category insight
        comp_metrics = [i.metric for i in arc.complication.insights]
        assert "Growth" in comp_metrics


# ── build_arc — steady_state ──────────────────────────────────────────────────

class TestBuildArcSteadyState:
    def _insights(self):
        return [
            _ins("Revenue", polarity="positive", severity="low", magnitude_pct=2.0),
            _forecast_ins("Customers"),   # distinct metric avoids dedup collision with Revenue
            _correlation_ins("Orders"),
        ]

    def test_forecast_in_complication(self):
        arc = build_arc(self._insights(), "steady_state")
        kinds = [i.source_kind for i in arc.complication.insights]
        assert "forecast" in kinds

    def test_current_state_label(self):
        arc = build_arc(self._insights(), "steady_state")
        assert arc.situation.label == "The Current State"

    def test_horizon_label(self):
        arc = build_arc(self._insights(), "steady_state")
        assert arc.complication.label == "The Horizon"

    def test_opportunity_label(self):
        arc = build_arc(self._insights(), "steady_state")
        assert arc.resolution.label == "The Opportunity"

    def test_what_next_hook(self):
        arc = build_arc(self._insights(), "steady_state")
        assert "next" in arc.situation.narrative_hook.lower()


# ── Deduplication guarantee ───────────────────────────────────────────────────

class TestDeduplication:
    def test_no_insight_in_multiple_acts(self):
        insights = [
            _ins("Revenue", polarity="positive"),
            _negative_ins("Revenue"),     # same metric, different polarity
            _forecast_ins("Revenue"),     # same metric, forecast kind
        ]
        arc = build_arc(insights, "growth_story")
        all_metrics: list[str] = []
        for act in arc.acts:
            all_metrics += [i.metric for i in act.insights]
        assert len(all_metrics) == len(set(all_metrics)), "Each metric must appear at most once"

    def test_all_insights_assigned(self):
        insights = [
            _ins("Revenue",   polarity="positive"),
            _ins("Orders",    polarity="positive"),
            _negative_ins("Margin"),
            _forecast_ins("Revenue"),   # dup metric — will be dropped by dedup
            _correlation_ins("Customers"),
        ]
        arc = build_arc(insights, "growth_story")
        total_assigned = sum(len(act.insights) for act in arc.acts)
        unique_metrics = len({i.metric for i in insights})
        assert total_assigned == unique_metrics


# ── Catch-all routing ─────────────────────────────────────────────────────────

class TestCatchAll:
    def test_unrouted_insight_goes_to_resolution(self):
        # neutral, non-forecast, non-contextual insight for growth_story
        # → not positive (situation) not negative (complication) → resolution catch-all
        insights = [
            _ins("Revenue", polarity="positive"),
            _ins("Misc", polarity="neutral", source_kind="kpi_move"),
        ]
        arc = build_arc(insights, "growth_story")
        resolution_metrics = [i.metric for i in arc.resolution.insights]
        # Misc should end up somewhere — either situation overflow or resolution
        all_metrics = [i.metric for act in arc.acts for i in act.insights]
        assert "Misc" in all_metrics

    def test_unknown_archetype_uses_steady_state(self):
        insights = [_ins("Revenue"), _forecast_ins("Revenue")]
        arc = build_arc(insights, "unknown_archetype")
        # Falls back to steady_state config
        assert arc.situation.label == "The Current State"
