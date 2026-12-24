"""
Phase 31 S8 — Analytical Depth Audit.

Classifies every insight in the graph as Descriptive / Diagnostic / Predictive / Prescriptive so
the platform can SEE whether it is explaining business reality or just narrating numbers. The goal
is a high depth_score (less descriptive, more diagnostic/predictive/prescriptive).
"""
from __future__ import annotations

from .models import DepthAudit

DESCRIPTIVE = "descriptive"
DIAGNOSTIC = "diagnostic"
PREDICTIVE = "predictive"
PRESCRIPTIVE = "prescriptive"

_DIAGNOSTIC_HINTS = ("because", "driven by", "contributed", "due to", "as a result", "means",
                     "concentration", "monetiz", "margin", "reflects", "since")
_PREDICTIVE_HINTS = ("projected", "forecast", "outlook", "expected", "over the next", "ahead",
                     "would", "could", "risk", "trajectory")


def classify_depth(graph) -> DepthAudit:
    items: list[dict] = []

    # Observations (signals) describe behaviour → descriptive, unless they name a cause → diagnostic.
    for s in getattr(graph, "observations", []) or []:
        items.append(_item(s.behavior, _refine(s.behavior, DESCRIPTIVE), "signal"))

    # Relationships explain what a combination MEANS → diagnostic.
    for r in getattr(graph, "relationships", []) or []:
        items.append(_item(r.implication, DIAGNOSTIC, "relationship"))

    # Drivers explain contribution-to-change → diagnostic.
    for d in getattr(graph, "drivers", []) or []:
        items.append(_item(_g(d, "explanation"), DIAGNOSTIC, "driver"))

    # Forecasts/outlook → predictive.
    for f in getattr(graph, "forecasts", []) or []:
        items.append(_item(_g(f, "statement"), PREDICTIVE, "forecast"))

    # Risks are forward-looking threats → predictive.
    for r in getattr(graph, "risks", []) or []:
        items.append(_item(_g(r, "impact") or _g(r, "title"), PREDICTIVE, "risk"))

    # Opportunities + recommendations call for action → prescriptive.
    for o in getattr(graph, "opportunities", []) or []:
        items.append(_item(o.title, PRESCRIPTIVE, "opportunity"))
    for r in getattr(graph, "recommendations", []) or []:
        items.append(_item(_g(r, "action") or _g(r, "title"), PRESCRIPTIVE, "recommendation"))

    items = [it for it in items if it["text"]]
    counts = {DESCRIPTIVE: 0, DIAGNOSTIC: 0, PREDICTIVE: 0, PRESCRIPTIVE: 0}
    for it in items:
        counts[it["class"]] += 1
    return DepthAudit(
        descriptive_count=counts[DESCRIPTIVE], diagnostic_count=counts[DIAGNOSTIC],
        predictive_count=counts[PREDICTIVE], prescriptive_count=counts[PRESCRIPTIVE], items=items)


def _refine(text: str, default: str) -> str:
    """A descriptive item that names a cause/outlook is really diagnostic/predictive."""
    t = (text or "").lower()
    if any(h in t for h in _PREDICTIVE_HINTS):
        return PREDICTIVE
    if any(h in t for h in _DIAGNOSTIC_HINTS):
        return DIAGNOSTIC
    return default


def _item(text, cls, source) -> dict:
    return {"text": (text or "").strip(), "class": cls, "source": source}


def _g(obj, attr) -> str:
    if isinstance(obj, dict):
        return obj.get(attr, "") or ""
    return getattr(obj, attr, "") or ""
