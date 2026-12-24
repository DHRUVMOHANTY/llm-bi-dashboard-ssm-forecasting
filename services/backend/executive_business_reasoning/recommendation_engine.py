"""
Phase 69, Module 8 — Recommendation Generator (Problem -> Root Cause -> Business Lever -> Action ->
Expected Outcome).

Enriches the SAME forecast-aware ``Recommendation`` objects Phase 29B.3 already computes — never a
second, independent recommendation generator, and never generic advice ("build a growth engine"):
the "root cause" is the recommendation's own evidence-backed rationale (already cites driver/risk
magnitude and the forecast outlook); the "business lever" is the highest-importance CONTROLLABLE
KPI the causal graph names as a parent of the target metric (a real, authored, controllable
variable — not the target metric itself, which leadership cannot directly pull). Falls back to the
target metric's own polarity-driven verb ("Reduce X" / "Increase X") only when the causal graph has
no parent coverage — still grounded in authored polarity, never a hardcoded metric name.
"""
from __future__ import annotations

from ._common import pack_for, resolve_concept
from .models import CausalGraph, EBRERecommendation

_VERB_FOR_POLARITY = {"lower_is_better": "Reduce", "higher_is_better": "Increase"}


def _lever_label(concept) -> str:
    if concept is None:
        return "the underlying driver"
    verb = _VERB_FOR_POLARITY.get(concept.polarity, "Manage")
    return f"{verb} {concept.name}"


def _primary_lever(concept, adapter, graph: CausalGraph):
    """The highest-importance authored PARENT of ``concept`` — a controllable lever, distinct from
    the (typically lagging, uncontrollable) target metric itself. ``None`` when the causal graph
    has no coverage for this concept."""
    if concept is None:
        return None
    pack = pack_for(adapter)
    if pack is None:
        return None
    parent_ids = graph.parents_of(concept.id)
    candidates = [pack.concepts.get(pid) for pid in parent_ids]
    candidates = [c for c in candidates if c is not None]
    if not candidates:
        return None
    return max(candidates, key=lambda c: c.importance)


def generate_recommendations(bundle, adapter, graph: CausalGraph) -> list[EBRERecommendation]:
    """One ``EBRERecommendation`` per existing forecast-aware ``Recommendation``. Empty when the
    bundle carries none (never fabricated to fill the slot)."""
    recs = getattr(bundle, "recommendations_v2", None) or []
    out = []
    for rec in recs:
        concept = resolve_concept(rec.metric, adapter) if rec.metric else None
        lever_concept = _primary_lever(concept, adapter, graph)
        business_lever = _lever_label(lever_concept) if lever_concept is not None else _lever_label(concept)
        validation_metric = concept.name if concept is not None else (rec.metric or "")
        out.append(EBRERecommendation(
            problem=rec.title, root_cause=rec.rationale, business_lever=business_lever,
            action=rec.action, expected_outcome=rec.expected_impact or
            "Outcome tracked against the cited forecast scenario.",
            metric=rec.metric, confidence=rec.confidence, validation_metric=validation_metric))
    return out
