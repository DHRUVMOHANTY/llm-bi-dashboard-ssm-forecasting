"""
Phase 44 (live) — injecting Risk / Comparison / Opportunity layouts into a live package deck.

Guarantees: (1) slides are built only from real graph nodes (no fabrication), (2) nothing is
added when the graph has no risk/tension/opportunity (honest empty), (3) injection is idempotent,
(4) layouts sit BEFORE the decision close, (5) the deck's existing slides are preserved.
"""
from __future__ import annotations

from narrative_graph import build_layout_slides, inject_layout_slides
from narrative_graph.models import (
    Direction, Fact, Implication, NarrativeGraph, Opportunity, Polarity, Risk)


def _rich_graph():
    return NarrativeGraph(
        subject="Superstore", headline="Growth Is Real But Margin Is Slipping",
        facts=(Fact(id="f0", statement="Sales is growing 18%.", polarity=Polarity.POSITIVE,
                    direction=Direction.UP, importance=0.9),
               Fact(id="f1", statement="Profit margin contracted 9%.", polarity=Polarity.NEGATIVE,
                    direction=Direction.DOWN, importance=0.8)),
        risks=(Risk(id="r0", title="Concentration", statement="Revenue depends on one region",
                    severity="high", timeframe="Now"),),
        opportunities=(Opportunity(id="o0", title="Replicate West", statement="Apply to the East",
                                   potential="High potential"),),
        implications=(Implication(id="i0", statement="Growth is real but not durable.",
                                  polarity=Polarity.NEGATIVE, importance=0.8),))


def _deck():
    return {"slides": [
        {"id": "s0", "type": "hero"}, {"id": "s1", "type": "insight"},
        {"id": "s2", "type": "kpi"}, {"id": "s3", "type": "decisionRecommendation"},
        {"id": "s4", "type": "summary"}], "slideCount": 5}


def test_builds_all_three_from_real_nodes():
    slides = build_layout_slides(_rich_graph())
    types = {s["type"] for s in slides}
    assert types == {"risk", "comparison", "opportunity"}
    risk = next(s for s in slides if s["type"] == "risk")
    assert risk["risks"][0]["severity"] == "high"
    cmp = next(s for s in slides if s["type"] == "comparison")
    assert cmp["left"]["tone"] == "positive" and cmp["right"]["tone"] == "negative"
    opp = next(s for s in slides if s["type"] == "opportunity")
    assert "%" not in (opp["opportunities"][0]["potential"] or "")  # qualitative, not fabricated


def test_injects_before_decision_close_and_preserves_deck():
    deck = _deck()
    changes = inject_layout_slides(deck, _rich_graph())
    assert set(changes) == {"+risk", "+comparison", "+opportunity"}
    types = [s["type"] for s in deck["slides"]]
    # original close slides preserved, layouts sit before the decision
    assert types[0] == "hero" and types[-1] == "summary"
    assert types.index("risk") < types.index("decisionRecommendation")
    assert deck["slideCount"] == len(deck["slides"]) == 8


def test_idempotent_no_duplicate():
    deck = _deck()
    inject_layout_slides(deck, _rich_graph())
    n = len(deck["slides"])
    again = inject_layout_slides(deck, _rich_graph())
    assert again == [] and len(deck["slides"]) == n


def test_honest_empty_on_flat_graph():
    # A stagnation graph: neutral facts, no risk, no opportunity → NOTHING injected.
    flat = NarrativeGraph(
        subject="Chinook", headline="The Business Is Standing Still",
        facts=(Fact(id="f0", statement="Revenue is broadly flat.", polarity=Polarity.NEUTRAL),))
    deck = _deck()
    assert inject_layout_slides(deck, flat) == []
    assert len(deck["slides"]) == 5  # untouched


def test_comparison_needs_both_polarities():
    one_sided = NarrativeGraph(
        subject="X", headline="All up",
        facts=(Fact(id="f0", statement="Sales up.", polarity=Polarity.POSITIVE),))
    assert all(s["type"] != "comparison" for s in build_layout_slides(one_sided))
