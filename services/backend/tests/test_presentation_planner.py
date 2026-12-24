"""
Phase 46A/B — the Presentation Planner (the persuasive StoryPlan).

Guarantees: (1) every beat is sourced from governed nodes (Rule 1 — no invention); (2) the arc is
ordered for persuasion: Situation → Complication → Evidence → Decision (Rule 3); (3) archetypes are
RESOLVED from narrative role, not a fixed template (Rule 4 — the decision becomes a Decision slide,
a contribution becomes a Comparison); (4) each beat carries one headline idea (Rule 2); (5) a thin
graph yields a short, honest plan, never fabricated filler; (6) rhythm avoids same-archetype runs.
"""
from __future__ import annotations

from narrative_graph.models import (
    Decision, Direction, Driver, Evidence, Fact, Forecast, Implication,
    NarrativeGraph, Opportunity, Polarity, Risk, Situation, Thesis)
from presentation_planner import Archetype, Role, StoryPlan, plan_story


def _graph() -> NarrativeGraph:
    return NarrativeGraph(
        subject="Northwind",
        headline="Growth Is Real But Concentrated",
        archetype="growth_concentration",
        facts=(
            Fact(id="f0", statement="Revenue grew 18% to $1.4M.", metric="Revenue", value=1.4,
                 polarity=Polarity.POSITIVE, direction=Direction.UP, importance=0.95),
            Fact(id="f1", statement="One region drives 60% of the gain.", polarity=Polarity.NEUTRAL,
                 importance=0.7),
        ),
        drivers=(Driver(id="d0", title="West expansion", statement="The West drove most of the gain.",
                        contribution_pct=62.0, evidence_ids=("e0",)),),
        risks=(Risk(id="r0", title="Concentration risk", statement="60% of growth sits in one region.",
                    severity="high"),),
        opportunities=(Opportunity(id="o0", title="Replicate the West playbook",
                                   statement="Apply the winning motion in the East."),),
        forecasts=(Forecast(id="fc0", metric="Revenue",
                            statement="Revenue is projected to grow 15% over 12 months.",
                            direction=Direction.UP, projected_change_pct=15.0),),
        evidence=(Evidence(id="e0", statement="West +24% YoY", metric="Revenue"),),
        implications=(Implication(id="i0", statement="The growth is fragile — it rests on one region.",
                                  polarity=Polarity.NEGATIVE, importance=0.85),),
        decision=Decision(headline="Diversify the growth base",
                          rationale="Reduce single-region dependence.",
                          cost_of_inaction="A regional shock would erase the gain.", confidence=0.72),
    )


def _thesis() -> Thesis:
    return Thesis(
        headline="Growth Is Real But Concentrated",
        situation=Situation(current_state="Revenue is up 18% but concentrated.", trend_state="growing"),
        business_consequence="A regional shock would erase the gain.",
        what_to_do="Diversify the growth base")


def test_plan_is_grounded_no_invention():
    g = _graph()
    plan = plan_story(g, _thesis())
    assert isinstance(plan, StoryPlan) and plan.beats
    # Rule 1: every node id a beat rests on exists in the governed graph.
    assert plan.node_ids() <= g.node_ids()


def test_arc_is_ordered_situation_before_decision():
    plan = plan_story(_graph(), _thesis())
    roles = [b.role for b in plan.beats]
    assert roles[0] is Role.OPENING
    # Situation/complication/evidence all precede the decision (persuasive order, Rule 3).
    dec = roles.index(Role.DECISION)
    assert Role.SITUATION in roles and roles.index(Role.SITUATION) < dec
    assert Role.COMPLICATION in roles and roles.index(Role.COMPLICATION) < dec


def test_archetype_resolved_from_role_not_template():
    plan = plan_story(_graph(), _thesis())
    by_role = {b.role: b for b in plan.beats}
    # The decision node becomes a Decision slide; the risk becomes a Risk slide; the attributed
    # driver becomes a Comparison; the situation number becomes a Big Number.
    assert by_role[Role.DECISION].archetype is Archetype.DECISION
    assert by_role[Role.COMPLICATION].archetype is Archetype.RISK
    assert by_role[Role.SITUATION].archetype is Archetype.BIG_NUMBER
    assert by_role[Role.EVIDENCE].archetype is Archetype.COMPARISON   # driver had contribution_pct


def test_one_idea_per_slide_and_focal_point():
    plan = plan_story(_graph(), _thesis())
    sit = next(b for b in plan.beats if b.role is Role.SITUATION)
    # Big-number beat carries one headline + a concrete focal point (Rule 2 + Rule F).
    assert sit.focus and "%" in sit.focus or "1.4" in (sit.focus or "")
    # Every beat has a non-empty single headline.
    assert all(b.headline.strip() for b in plan.beats)


def test_render_types_are_frontend_supported():
    plan = plan_story(_graph(), _thesis())
    supported = {"hero", "stat", "comparison", "chart", "insight", "risk",
                 "opportunity", "decision", "timeline", "recommendation", "section"}
    assert {b.render_type for b in plan.beats} <= supported


def test_rhythm_no_same_archetype_back_to_back():
    plan = plan_story(_graph(), _thesis())
    arches = [b.archetype for b in plan.beats]
    assert all(a != b for a, b in zip(arches, arches[1:]))


def test_thin_graph_is_short_not_fabricated():
    g = NarrativeGraph(subject="X", headline="Sales Are Flat",
                       facts=(Fact(id="f0", statement="Sales held flat.", polarity=Polarity.NEUTRAL,
                                   importance=0.5),))
    plan = plan_story(g)
    # No decision, no risk, no opportunity → a short honest plan, all grounded, no filler.
    assert plan.beats and plan.node_ids() <= g.node_ids()
    assert all(b.role in (Role.OPENING, Role.SITUATION) for b in plan.beats)


def test_deterministic():
    g, t = _graph(), _thesis()
    assert plan_story(g, t).to_dict() == plan_story(g, t).to_dict()
