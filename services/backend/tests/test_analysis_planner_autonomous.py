"""
Phase 27 S7 — tests for Autonomous Executive Mode.

Proves that with NO prompt the plan reads as an intentional senior-analyst review: a
data-driven objective, an executive briefing (headline/situation/complication/outlook/
priorities), ranked insights, evidence-backed recommendations, and intent-matched charts —
all from the data alone.

Run: pytest tests/test_analysis_planner_autonomous.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from analysis_planner import ExecutiveBriefing, autonomous_plan, build_analysis_plan, build_briefing


# ── Fakes ─────────────────────────────────────────────────────────────────────

def _measure(name, fmt="currency", mtype="additive", agg="SUM"):
    return SimpleNamespace(name=name, format_hint=fmt, metric_type=mtype, aggregation=agg)


def _model():
    return SimpleNamespace(
        name="Northwind",
        all_measures=lambda: [_measure("Revenue"),
                              _measure("Customer Count", fmt="number", agg="COUNT")],
        all_dimensions=lambda: [SimpleNamespace(name="Category", kind="categorical",
                                                cardinality=8, is_high_cardinality=False),
                                SimpleNamespace(name="Country", kind="geographic",
                                                cardinality=20, is_high_cardinality=False)],
        all_time_dimensions=lambda: [SimpleNamespace(name="OrderDate")],
    )


def _finding(column="Revenue", severity="positive", score=85.0, magnitude_pct=30.0, kind="kpi_move"):
    return SimpleNamespace(column=column, kind=kind, severity=severity, score=score,
                           magnitude_pct=magnitude_pct)


def _insight(metric="Revenue", severity="high", confidence=0.75, magnitude_pct=30.0,
             category="growth", polarity="positive"):
    return SimpleNamespace(metric=metric, severity=severity, confidence=confidence,
                           magnitude_pct=magnitude_pct, category=category, polarity=polarity,
                           observation=f"{metric} grew {abs(magnitude_pct):.1f}% year-over-year.",
                           recommendation="prose")


def _pa(polarity="positive"):
    from narrative_polarity.models import Polarity, PolarityAssessment
    return PolarityAssessment(polarity=Polarity(polarity))


def _bundle(findings=None, insights=None, polarity="positive", archetype="growth_story"):
    return SimpleNamespace(
        findings=findings if findings is not None else [_finding()],
        insights=insights if insights is not None else [_insight()],
        forecasts={}, archetype_id=archetype, source_name="Northwind", polarity=_pa(polarity))


# ── Autonomous flag + objective ───────────────────────────────────────────────

class TestAutonomousObjective:
    def test_no_prompt_sets_autonomous_flag(self):
        plan = build_analysis_plan("", _bundle(), _model())
        assert plan.autonomous is True
        assert plan.objective.mode == "explore"

    def test_prompt_clears_autonomous_flag(self):
        plan = build_analysis_plan("revenue growth", _bundle(), _model())
        assert plan.autonomous is False

    def test_objective_is_data_driven_not_generic(self):
        # The dominant finding (Revenue +30%) should appear in the objective — not a
        # generic "review the data" template.
        plan = build_analysis_plan("", _bundle(), _model())
        assert "Revenue" in plan.objective.statement
        assert "30.0%" in plan.objective.statement

    def test_objective_reflects_decline(self):
        b = _bundle(findings=[_finding("Revenue", severity="negative", magnitude_pct=-25.0)],
                    insights=[_insight("Revenue", severity="critical", magnitude_pct=-25.0,
                                       category="risk", polarity="negative")],
                    polarity="negative")
        plan = build_analysis_plan("", b, _model())
        assert "Revenue" in plan.objective.statement
        assert "25.0%" in plan.objective.statement and "decline" in plan.objective.statement.lower()

    def test_autonomous_plan_helper(self):
        plan = autonomous_plan(_bundle(), _model())
        assert plan.autonomous is True
        assert plan.briefing is not None


# ── Executive briefing ────────────────────────────────────────────────────────

class TestExecutiveBriefing:
    def test_plan_has_briefing(self):
        plan = build_analysis_plan("", _bundle(), _model())
        assert isinstance(plan.briefing, ExecutiveBriefing)
        assert plan.briefing.autonomous is True

    def test_briefing_headline_leads_with_top_insight(self):
        plan = build_analysis_plan("", _bundle(), _model())
        assert "Revenue" in plan.briefing.headline
        assert "30.0%" in plan.briefing.headline

    def test_briefing_all_sections_populated(self):
        plan = build_analysis_plan("", _bundle(), _model())
        b = plan.briefing
        for f in ("headline", "situation", "complication", "outlook"):
            assert len(getattr(b, f)) > 15

    def test_briefing_priorities_from_recommendations(self):
        plan = build_analysis_plan("", _bundle(), _model())
        assert plan.briefing.priorities
        assert plan.briefing.priorities[0] == plan.recommendations[0].action

    def test_positive_situation_framing(self):
        plan = build_analysis_plan("", _bundle(polarity="positive"), _model())
        assert "strength" in plan.briefing.situation.lower()

    def test_negative_situation_framing(self):
        b = _bundle(insights=[_insight("Revenue", severity="critical", magnitude_pct=-25.0,
                                       category="risk", polarity="negative")],
                    polarity="negative")
        plan = build_analysis_plan("", b, _model())
        assert "pressure" in plan.briefing.situation.lower()

    def test_complication_names_the_risk(self):
        b = _bundle(insights=[_insight("Revenue", severity="high", magnitude_pct=20.0,
                                       category="growth", polarity="positive"),
                              _insight("Margin", severity="high", magnitude_pct=-18.0,
                                       category="risk", polarity="negative")],
                    polarity="mixed")
        plan = build_analysis_plan("", b, _model())
        assert "Margin" in plan.briefing.complication


# ── build_briefing unit ───────────────────────────────────────────────────────

class TestBuildBriefingUnit:
    def test_empty_insights_falls_back_to_objective(self):
        obj = SimpleNamespace(statement="Review of performance.")
        b = build_briefing(obj, [], [], polarity=None, autonomous=True)
        assert b.headline == "Review of performance."
        assert b.autonomous is True

    def test_no_negative_insight_watch_item(self):
        obj = SimpleNamespace(statement="x")
        ins = [SimpleNamespace(metric="Revenue", polarity="positive", magnitude_pct=20.0,
                               severity="high", observation="Revenue grew."),
               SimpleNamespace(metric="Orders", polarity="positive", magnitude_pct=8.0,
                               severity="medium", observation="Orders grew.")]
        b = build_briefing(obj, ins, [], polarity=_pa("positive"))
        assert "watch-item" in b.complication.lower()
        assert "Orders" in b.complication


# ── Full autonomous output is complete ────────────────────────────────────────

class TestAutonomousCompleteness:
    def test_autonomous_produces_full_review(self):
        plan = autonomous_plan(_bundle(), _model())
        # objective + investigation + narrative + charts + recommendations, all from data alone
        assert plan.objective.statement
        assert plan.answerable_questions()
        assert plan.briefing is not None
        assert all(e.chart_type for e in plan.required_evidence)
        assert plan.recommendations
        assert plan.prioritized_insights

    def test_autonomous_selects_high_value_themes(self):
        # A strong negative finding should pull RISK into the autonomous investigation.
        b = _bundle(findings=[_finding("Revenue", severity="negative", score=85.0, magnitude_pct=-30.0)],
                    insights=[_insight("Revenue", severity="critical", magnitude_pct=-30.0,
                                       category="risk", polarity="negative")],
                    polarity="negative")
        plan = autonomous_plan(b, _model())
        assert "risk" in {q.theme for q in plan.business_questions}

    def test_no_bundle_autonomous_still_forms(self):
        plan = autonomous_plan(None, _model())
        assert plan.autonomous is True
        assert plan.briefing is not None
        assert plan.answerable_questions()
