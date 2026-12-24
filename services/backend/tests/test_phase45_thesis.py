"""
Phase 45 — the Executive Thesis: the single narrative spine all artifacts open on.

Guarantees: (1) a thesis rests on at least one governed finding (Rule 1); (2) the three
role-framings tell the same claim with a different LEAD by ARTIFACT role — dashboard "what is
happening", memo "why it matters", presentation "what to do" (Rules 3-4); (3) the thesis never
LEADS with a vanity/technical metric the governance gate would scrub. There is ONE narration
style — no audience persona reframing.
"""
from __future__ import annotations

from narrative_graph import compose_thesis
from narrative_graph.models import (
    Decision, Direction, Fact, Forecast, Implication, NarrativeGraph, Opportunity, Polarity, Risk)


def _rich_graph():
    return NarrativeGraph(
        subject="Northwind",
        headline="Growth Is Real But Concentrated",
        archetype="growth_concentration",
        facts=(
            Fact(id="f0", statement="Revenue grew 18% to $1.4M.", polarity=Polarity.POSITIVE,
                 direction=Direction.UP, importance=0.95),
            Fact(id="f1", statement="Margin slipped 3 points on rising freight cost.",
                 polarity=Polarity.NEGATIVE, direction=Direction.DOWN, importance=0.8),
            Fact(id="f2", statement="One region drives 60% of the gain.", polarity=Polarity.NEUTRAL,
                 importance=0.7),
        ),
        implications=(Implication(id="i0", statement="The growth is real but fragile — it rests on a single region.",
                                  polarity=Polarity.NEGATIVE, importance=0.85),),
        risks=(Risk(id="r0", title="Concentration", statement="60% of growth in one region.",
                    severity="high"),),
        opportunities=(Opportunity(id="o0", title="Replicate", statement="Apply the winning playbook east."),),
        forecasts=(Forecast(id="fc0", metric="Revenue", statement="Revenue is projected to grow 15% over 12 months.",
                            direction=Direction.UP, projected_change_pct=15.0),),
        decision=Decision(headline="Diversify the growth base", rationale="Reduce single-region dependence.",
                          confidence=0.72, cost_of_inaction="A regional shock would erase the gain."),
    )


def test_thesis_is_grounded_and_complete():
    th = compose_thesis(_rich_graph())
    assert th is not None
    assert th.headline == "Growth Is Real But Concentrated"
    assert th.situation and th.situation.trend_state == "growing"
    assert th.business_consequence                       # the 'so what' is present
    assert th.what_is_happening and th.why_it_matters and th.what_to_do
    assert th.what_to_do == "Diversify the growth base"  # presentation leads on the decision


def test_role_framings_same_claim_different_lead():
    th = compose_thesis(_rich_graph())
    # Rule 3-4: one headline; three distinct leads (emphasis differs, meaning identical).
    assert th.what_is_happening != th.what_to_do
    # dashboard leads on state, presentation on action
    assert "Diversify" in th.what_to_do


def test_rule1_no_thesis_without_a_finding():
    empty = NarrativeGraph(subject="X")
    assert compose_thesis(empty) is None


def test_never_leads_with_vanity_metric():
    g = NarrativeGraph(
        subject="Chinook", headline="Sales Has Plateaued", archetype="strategic_stagnation",
        facts=(Fact(id="f0", statement="Record Count shows adverse movement that needs attention.",
                    polarity=Polarity.NEGATIVE, importance=1.0),))
    th = compose_thesis(g)
    assert th is not None
    # The situation falls back to the (gate-clean) headline, not the vanity-metric fact.
    assert "Record Count" not in th.situation.current_state
    assert th.situation.current_state == "Sales Has Plateaued"


def test_single_narration_no_persona_param():
    """There is ONE narration style — compose_thesis takes no perspective/persona argument, and the
    thesis carries no audience lens. Artifact role (not user persona) is the only framing axis."""
    import inspect

    from narrative_graph import compose_thesis as ct
    assert list(inspect.signature(ct).parameters) == ["graph"]
    th = compose_thesis(_rich_graph())
    assert not hasattr(th, "perspective_lens")
    assert "perspectiveLens" not in th.to_dict()
