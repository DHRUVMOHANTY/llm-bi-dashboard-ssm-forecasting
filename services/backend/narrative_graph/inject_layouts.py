"""
Phase 44 (live wiring) — inject the authored Risk / Comparison / Opportunity layouts into a
LIVE package presentation.

The live package deck is built by the semantic/legacy pipeline. Rather than swap the whole deck
(and lose its forecast/decision/outcome slides), we INJECT the three real-data layouts into it —
the same surface-adapter pattern as decision_intelligence / evidence_graph / outcome_modeling.

Honesty: every slide is built from real NarrativeGraph nodes (graph.risks, both-polarity facts,
graph.opportunities). Nothing is fabricated; if the graph has no risks/opportunities/tension,
no slide is added.
"""
from __future__ import annotations

from .models import NarrativeGraph, Polarity


def build_layout_slides(graph: NarrativeGraph) -> list[dict]:
    """The Risk / Comparison / Opportunity slide dicts the graph supports (subset of the SCQA
    renderer, identical shapes). Returns [] when the graph supports none of them."""
    slides: list[dict] = []

    if graph.risks:
        slides.append({
            "id": "slide_risk", "type": "risk", "title": "What could break this",
            "subtitle": "The tension to confront",
            "risks": [{
                "title": r.title, "detail": r.statement,
                "severity": r.severity, "timeframe": r.timeframe,
            } for r in graph.risks[:4]],
        })

    pos = [f for f in graph.facts if f.polarity is Polarity.POSITIVE]
    neg = [f for f in graph.facts if f.polarity is Polarity.NEGATIVE]
    if pos and neg:
        slides.append({
            "id": "slide_comparison", "type": "comparison", "title": "The picture cuts both ways",
            "left": {"label": "Strength", "points": [f.statement for f in pos[:3]], "tone": "positive"},
            "right": {"label": "Pressure", "points": [f.statement for f in neg[:3]], "tone": "negative"},
            "verdict": graph.implications[0].statement if graph.implications else None,
        })

    if graph.opportunities:
        slides.append({
            "id": "slide_opportunity", "type": "opportunity", "title": "Where the upside is",
            "subtitle": "Framed for action",
            "opportunities": [{
                "title": o.title, "detail": o.statement, "potential": o.potential,
            } for o in graph.opportunities[:4]],
        })

    return slides


# Slide types the layout block should sit BEFORE — the deck's "what to do" close.
_CLOSE_TYPES = ("decisionRecommendation", "decision", "decisionEvidence", "recommendation",
                "outcomeScenarios", "executionRoadmap", "summary")


def inject_layout_slides(pres_schema: dict, graph: NarrativeGraph) -> list[str]:
    """Insert the layout slides into a live deck, just before the decision/close slides. Idempotent
    (won't duplicate a layout already present). Returns a list of change notes; never raises into
    the caller."""
    slides = pres_schema.get("slides")
    if not isinstance(slides, list) or not slides:
        return []
    candidates = build_layout_slides(graph)
    if not candidates:
        return []
    existing_types = {s.get("type") for s in slides if isinstance(s, dict)}
    to_add = [s for s in candidates if s["type"] not in existing_types]
    if not to_add:
        return []
    anchor = next((i for i, s in enumerate(slides)
                   if isinstance(s, dict) and s.get("type") in _CLOSE_TYPES), len(slides))
    pres_schema["slides"] = slides[:anchor] + to_add + slides[anchor:]
    pres_schema["slideCount"] = len(pres_schema["slides"])
    return [f"+{s['type']}" for s in to_add]
