"""
Phase 44 slice 3c — Dashboard renderer over the NarrativeGraph.

Proves the dashboard is DENSE & exploratory (every fact/driver/risk/opportunity → its own card),
the structural opposite of the evidence-heavy memo, and that both surfaces render from one graph
with the same facts but different composition. Honesty: no fabricated chart widgets.
"""
from __future__ import annotations

from narrative_graph import build_dashboard_from_graph, build_memo_from_graph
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
            Fact(id="f2", statement="Order volume is broadly flat year on year.",
                 metric="Orders", polarity=Polarity.NEUTRAL, direction=Direction.FLAT,
                 importance=0.5),
        ),
        drivers=(Driver(id="d0", title="West expansion", statement="West region drove most of the gain",
                        contribution_pct=62.0, evidence_ids=("e0",)),),
        risks=(Risk(id="r0", title="Concentration", statement="Revenue depends on one region",
                    severity="high"),),
        opportunities=(Opportunity(id="o0", title="Replicate West",
                                   statement="Replicate the West playbook in the East"),),
        implications=(Implication(id="i0", statement="Growth is real but not yet durable.",
                                  polarity=Polarity.NEGATIVE, importance=0.8, fact_ids=("f1",)),),
        evidence=(Evidence(id="e0", statement="West +24% YoY", metric="Sales"),),
        decision=Decision(headline="Diversify revenue beyond the West",
                          rationale="Concentration makes the gain fragile.",
                          cost_of_inaction="A West slowdown would erase the gain.", confidence=0.72),
    )


def test_dashboard_is_dense_one_card_per_node():
    dash = build_dashboard_from_graph(_graph(), dashboard_id="d1")
    widgets = dash["widgets"]
    # Every fact, driver, risk and opportunity becomes a card (+ exec summary + decision).
    # 3 facts + 1 driver + 1 risk + 1 opp + exec summary + decision = 8 cards.
    assert len(widgets) == 8
    # Risks & opportunities co-exist in one dense section.
    ro = [w for w in widgets if w["section"] == "risks_opportunities"]
    assert any("risk" in w.get("tags", []) for w in ro)
    assert any("opportunity" in w.get("tags", []) for w in ro)
    # The decision is rendered + leadershipDecision carries cost of inaction.
    assert dash["leadershipDecision"]["recommendedAction"] == "Diversify revenue beyond the West"
    assert "West slowdown" in dash["leadershipDecision"]["costOfInaction"]
    # Honesty: no chart widget is fabricated (the graph has no series).
    assert all(w["type"] != "chart" for w in widgets)
    # Empty sections are omitted (every emitted section has at least one card).
    used = {w["section"] for w in widgets}
    assert {s["id"] for s in dash["sections"]} <= used


def test_two_surfaces_one_graph_distinct_composition():
    g = _graph()
    memo = build_memo_from_graph(g, memo_id="m1")  # lens optional
    dash = build_dashboard_from_graph(g, dashboard_id="d1")

    # Same headline anchors both — one story.
    assert memo["title"] == dash["title"] == g.headline

    # Distinct composition:
    #   memo  → sections of prose, no slides/widgets  (evidence-heavy)
    #   dash  → widgets + layouts, no slides  (dense, exploratory)
    assert "sections" in memo and "slides" not in memo and "widgets" not in memo
    assert "widgets" in dash and "layouts" in dash and "slides" not in dash

    # Same West-led fact reaches both (not invented per surface).
    assert "West" in " ".join(p for s in memo["sections"] for p in s["paragraphs"])
    assert "West" in " ".join(str(w) for w in dash["widgets"])


def test_layout_covers_every_widget():
    dash = build_dashboard_from_graph(_graph(), dashboard_id="d1")
    laid = {l["widgetId"] for l in dash["layouts"]}
    for w in dash["widgets"]:
        assert w["id"] in laid
