"""
Phase 44 slice 3b — Memo renderer over the NarrativeGraph.

Proves the memo is EVIDENCE-HEAVY (claim → grounding): one canonical graph renders an
evidence-heavy memo whose claims are grounded in data points, never invented.
"""
from __future__ import annotations

from narrative_graph import build_memo_from_graph
from narrative_graph.models import (
    Decision, Direction, Driver, Evidence, Fact, Forecast, Implication,
    NarrativeGraph, Opportunity, Polarity, Risk,
)


def _graph() -> NarrativeGraph:
    return NarrativeGraph(
        subject="Superstore",
        headline="Growth Is Real But Margin Is Slipping",
        archetype="turnaround",
        facts=(
            Fact(id="f0", statement="Sales is growing 18%, led by the West region.",
                 metric="Sales", polarity=Polarity.POSITIVE, direction=Direction.UP,
                 importance=0.9),
            Fact(id="f1", statement="Profit margin contracted 9% as discounting deepened.",
                 metric="Profit", polarity=Polarity.NEGATIVE, direction=Direction.DOWN,
                 importance=0.8),
        ),
        drivers=(
            Driver(id="d0", title="West expansion", statement="West region drove most of the gain",
                   contribution_pct=62.0, evidence_ids=("e0",)),
        ),
        risks=(
            Risk(id="r0", title="Concentration", statement="Revenue depends on one region",
                 severity="high", evidence_ids=("e1",)),
        ),
        opportunities=(
            Opportunity(id="o0", title="Replicate West", statement="Replicate the West playbook in the East"),
        ),
        forecasts=(
            Forecast(id="fc0", metric="Sales", statement="Sales is projected to grow 11% over 12 months",
                     direction=Direction.UP, projected_change_pct=11.0, quality="moderate"),
        ),
        implications=(
            Implication(id="i0", statement="Growth is real but not yet durable.",
                        polarity=Polarity.NEGATIVE, importance=0.8, fact_ids=("f1",)),
        ),
        evidence=(
            Evidence(id="e0", statement="West +24% YoY", metric="Sales"),
            Evidence(id="e1", statement="West = 41% of revenue", metric="Concentration"),
        ),
        decision=Decision(headline="Diversify revenue beyond the West",
                          rationale="Concentration makes the gain fragile.",
                          cost_of_inaction="A West slowdown would erase the gain.",
                          confidence=0.72),
    )


def test_memo_is_evidence_heavy_and_complete():
    memo = build_memo_from_graph(_graph(), memo_id="m1")
    titles = [s["title"] for s in memo["sections"]]
    # The memo proves the story: evidence + risks + decision + a grounding appendix.
    assert "Executive Summary" in titles
    assert "The Evidence" in titles
    assert "Emerging Risks" in titles
    assert "Decision Required" in titles
    assert "Supporting Evidence" in titles
    # Evidence section grounds a claim in a data point (the "why believe this").
    evidence_text = " ".join(
        p for s in memo["sections"] if s["title"] == "The Evidence" for p in s["paragraphs"])
    assert "West +24% YoY" in evidence_text
    assert "contribution" in evidence_text.lower()
    # Decision section carries the cost of inaction + confidence.
    dec = " ".join(p for s in memo["sections"] if s["title"] == "Decision Required"
                   for p in s["paragraphs"])
    assert "Cost of inaction" in dec and "72%" in dec
    assert memo["recommendations"][0]["action"] == "Diversify revenue beyond the West"


def test_memo_grounds_the_west_led_claim_in_data():
    memo = build_memo_from_graph(_graph(), memo_id="m1")
    # Same canonical headline anchors the memo — one story.
    assert memo["title"] == _graph().headline
    # The evidence-heavy composition: prose sections incl. Supporting Evidence, never slides/widgets.
    assert "sections" in memo and any(s["title"] == "Supporting Evidence" for s in memo["sections"])
    assert "slides" not in memo and "widgets" not in memo
    # The West-led growth claim reaches the memo, not invented per surface.
    memo_text = " ".join(p for s in memo["sections"] for p in s["paragraphs"])
    assert "West" in memo_text


def test_no_lens_renders_neutral_memo():
    memo = build_memo_from_graph(_graph(), lens=None, memo_id="m1")
    assert memo["perspective"] is None
    assert "perspectiveLens" not in memo
    assert memo["sections"]  # still a complete memo
