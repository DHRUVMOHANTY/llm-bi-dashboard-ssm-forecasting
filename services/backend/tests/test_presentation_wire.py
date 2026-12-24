"""
Phase 46-WIRE — the StoryPlan owns the live deck's order.

Guarantees: (1) NUMBER-SAFE — re-ordering changes no slide's content (same slides, same figures,
only sequence + role tags); (2) it fixes the anti-persuasive case (a decision before any evidence
moves AFTER the evidence); (3) hero stays first, summary/close last; (4) it stamps the canonical
StoryPlan; (5) it is idempotent and deterministic.
"""
from __future__ import annotations

import copy

from narrative_graph.models import (
    Decision, Direction, Fact, NarrativeGraph, Polarity, Risk)
from presentation_planner import (
    apply_story_plan, build_focal_stat, inject_focal_beats, plan_story)


def _graph() -> NarrativeGraph:
    return NarrativeGraph(
        subject="Northwind", headline="Growth Is Real But Concentrated", archetype="growth",
        facts=(Fact(id="f0", statement="Revenue grew 18%.", value=1.4, polarity=Polarity.POSITIVE,
                    importance=0.95),),
        risks=(Risk(id="r0", title="Concentration", statement="60% in one region.", severity="high"),),
        decision=Decision(headline="Diversify", rationale="Reduce dependence.", confidence=0.7))


def _deck_decision_first() -> dict:
    # The anti-persuasive deck: the decision sits at position 1, before any evidence.
    return {
        "presentationId": "p1", "slideCount": 6,
        "slides": [
            {"id": "slide_hero", "type": "hero", "title": "Report"},
            {"id": "decision", "type": "decision", "title": "What This Means", "value": "$1.4M"},
            {"id": "slide_kpi", "type": "kpi", "title": "KPI Summary", "kpis": [{"v": 1.4}]},
            {"id": "slide_chart_0", "type": "chart", "title": "Revenue", "series": [1, 2, 3]},
            {"id": "slide_insights", "type": "insight", "title": "Insights"},
            {"id": "slide_forecast", "type": "forecast", "title": "Forecast", "series": [4, 5]},
        ],
    }


def test_number_safe_same_slides_only_reordered():
    deck = _deck_decision_first()
    original = {s["id"]: copy.deepcopy({k: v for k, v in s.items()}) for s in deck["slides"]}
    apply_story_plan(deck, plan_story(_graph()))
    # Same set of slides, and every slide's ORIGINAL fields are untouched (only storyRole added).
    assert {s["id"] for s in deck["slides"]} == set(original)
    for s in deck["slides"]:
        for k, v in original[s["id"]].items():
            assert s[k] == v                      # no figure / content changed


def test_decision_moves_after_evidence():
    deck = _deck_decision_first()
    apply_story_plan(deck, plan_story(_graph()))
    order = [s["type"] for s in deck["slides"]]
    assert order[0] == "hero"                     # hero pinned first
    # The decision now comes AFTER the kpi/chart/insight evidence (persuasive arc).
    assert order.index("decision") > order.index("kpi")
    assert order.index("decision") > order.index("chart")
    assert order.index("decision") > order.index("insight")
    # Forecast (appendix) sits at/near the end.
    assert order.index("forecast") >= order.index("decision")


def test_stamps_story_plan_and_roles():
    deck = _deck_decision_first()
    notes = apply_story_plan(deck, plan_story(_graph()))
    assert deck.get("storyPlan") and deck["storyPlan"]["beatCount"] >= 1
    assert deck.get("storyArc")
    assert all("storyRole" in s for s in deck["slides"])
    assert notes


def test_idempotent_and_deterministic():
    a, b = _deck_decision_first(), _deck_decision_first()
    plan = plan_story(_graph())
    apply_story_plan(a, plan)
    once = [s["id"] for s in a["slides"]]
    apply_story_plan(a, plan)                      # run twice
    twice = [s["id"] for s in a["slides"]]
    apply_story_plan(b, plan)
    other = [s["id"] for s in b["slides"]]
    assert once == twice == other


def test_noop_on_tiny_deck():
    deck = {"slides": [{"id": "h", "type": "hero"}, {"id": "s", "type": "summary"}]}
    assert apply_story_plan(deck, plan_story(_graph())) == []


# ── Focal Big Number (Phase 46F) ─────────────────────────────────────────────────────

def _graph_with_number() -> NarrativeGraph:
    return NarrativeGraph(
        subject="Northwind", headline="Growth Is Real", archetype="growth",
        facts=(Fact(id="f0", statement="Revenue grew 18% to $1.4M.", metric="Revenue", value=1.4,
                    change_pct=18.0, direction=Direction.UP, polarity=Polarity.POSITIVE,
                    importance=0.95),),
        decision=Decision(headline="Invest", rationale="x", confidence=0.7))


def test_focal_stat_is_governed_and_valid():
    g = _graph_with_number()
    stat = build_focal_stat(g, plan_story(g))
    assert stat and stat["type"] == "stat"
    assert stat["label"] == "Revenue"           # governed metric name
    assert stat["value"] in g.facts[0].statement  # figure is canonical text, not recomputed
    assert stat["trend"] == "up" and stat["change"] == 18.0


def test_focal_stat_injected_and_ordered_early():
    g = _graph_with_number()
    deck = {"slides": [{"id": "h", "type": "hero"}, {"id": "k", "type": "kpi"},
                       {"id": "c", "type": "chart"}], "slideCount": 3}
    plan = plan_story(g)
    notes = inject_focal_beats(deck, g, plan)
    assert notes and deck["slideCount"] == 4
    apply_story_plan(deck, plan)
    types = [s["type"] for s in deck["slides"]]
    assert types[0] == "hero" and types[1] == "stat"   # focal number leads, right after hero


def test_focal_stat_not_duplicated_when_stat_exists():
    g = _graph_with_number()
    deck = {"slides": [{"id": "h", "type": "hero"}, {"id": "s", "type": "stat", "value": "9%"}]}
    assert inject_focal_beats(deck, g, plan_story(g)) == []


def test_focal_stat_derives_clean_label_without_metric_field():
    # A composed fact often has no `metric` — a clean subject must still be lifted from the text.
    g = NarrativeGraph(subject="X", headline="Up",
                       facts=(Fact(id="f0", statement="Revenue grew 18% to $1.4M.", change_pct=18.0,
                                   direction=Direction.UP, polarity=Polarity.POSITIVE, importance=0.9),))
    stat = build_focal_stat(g, plan_story(g))
    assert stat and stat["label"] == "Revenue" and stat["value"] in g.facts[0].statement


def test_focal_stat_skips_projection_as_current_number():
    # The only numeric fact is a forecast → no focal SITUATION number (never show a projection as today).
    g = NarrativeGraph(subject="X", headline="Outlook",
                       facts=(Fact(id="f0", statement="Revenue is projected to grow 15% next year.",
                                   change_pct=15.0, importance=0.9),))
    assert build_focal_stat(g, plan_story(g)) is None


def test_focal_stat_skips_vanity_metric():
    g = NarrativeGraph(subject="X", headline="Flat",
                       facts=(Fact(id="f0", statement="Record Count rose 4% to 1,200.",
                                   metric="Record Count", change_pct=4.0, importance=0.9),))
    assert build_focal_stat(g, plan_story(g)) is None


# ── Story rhythm (Phase 46E) ─────────────────────────────────────────────────────────

def test_rhythm_breaks_same_type_runs_within_a_role():
    # Two charts land adjacent in the Evidence act; the insight between them should break the run.
    deck = {"slides": [
        {"id": "h", "type": "hero"},
        {"id": "c0", "type": "chart"},
        {"id": "c1", "type": "chart"},
        {"id": "ins", "type": "insight"},
        {"id": "dec", "type": "decision"},
    ], "slideCount": 5}
    original = {s["id"] for s in deck["slides"]}
    apply_story_plan(deck, plan_story(_graph()))
    types = [s["type"] for s in deck["slides"]]
    # No two adjacent slides share a type, and the same slides are all still present.
    assert all(a != b for a, b in zip(types, types[1:]))
    assert {s["id"] for s in deck["slides"]} == original
