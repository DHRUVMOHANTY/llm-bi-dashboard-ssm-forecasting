"""
Phase 69, Module 9 — Business Contradiction Engine.

Two concrete, deterministic checks — matching the mission's own named examples literally, not a
general contradiction-detection framework:

1. ``inverse_kpi_same_direction`` — two authored KPIs the pack links via ``related`` with OPPOSITE
   polarity (e.g. Retention higher_is_better / Attrition lower_is_better) both moved the SAME raw
   direction in the same period. Complementary, inversely-oriented KPIs moving together is either a
   computation bug or a narrative conflating two different things — always worth a flag.
2. ``optimistic_narrative_despite_declining_profit`` — any narrative surface (risk/recommendation/
   briefing/decision text, via the SAME ``business_plausibility.semantics.collect_texts`` Ruleset 3
   already reads) claims unqualified "healthy"/"strong"/"robust" growth while an authored
   profit-role KPI is actually declining.

Detection-only, matching Rulesets 3-5's own established precedent (``business_plausibility``):
a narrative-quality issue is reported for a human/knowledge-pack author to resolve, never silently
rewritten.
"""
from __future__ import annotations

from ._common import is_improving, observed_move, pack_for
from .models import Contradiction

_OPTIMISM_PHRASES = ("healthy growth", "strong performance", "robust growth",
                      "healthy profitable growth", "solid growth")


def _inverse_pair_contradictions(bundle, adapter) -> list[Contradiction]:
    pack = pack_for(adapter)
    if pack is None:
        return []
    seen: set[tuple[str, str]] = set()
    out: list[Contradiction] = []
    for cid, concept in pack.concepts.items():
        if concept.entity_type != "measure" or concept.polarity not in (
                "higher_is_better", "lower_is_better"):
            continue
        for rid in concept.related:
            if rid == cid or (rid, cid) in seen or (cid, rid) in seen:
                continue
            other = pack.concepts.get(rid)
            if other is None or other.polarity not in ("higher_is_better", "lower_is_better"):
                continue
            if other.polarity == concept.polarity:
                continue
            seen.add((cid, rid))
            dir_a, _ = observed_move(concept.name, bundle, adapter)
            dir_b, _ = observed_move(other.name, bundle, adapter)
            if dir_a == "flat" or dir_b == "flat" or dir_a != dir_b:
                continue
            out.append(Contradiction(
                kind="inverse_kpi_same_direction",
                message=f"{concept.name} and {other.name} are authored as related, "
                        f"inversely-oriented KPIs, but both moved {dir_a} in the same period — "
                        f"check whether one is miscomputed or the narrative conflates them.",
                subjects=(cid, rid), severity="medium"))
    return out


def _narrative_optimism_contradictions(bundle, briefing, decision_pkg, adapter) -> list[Contradiction]:
    pack = pack_for(adapter)
    if pack is None:
        return []
    declining_profit = [c for c in pack.concepts.values()
                         if c.concept_role == "profit" and is_improving(c.name, bundle, adapter) is False]
    if not declining_profit:
        return []
    try:
        from business_plausibility.semantics import collect_texts
    except Exception:
        return []
    out: list[Contradiction] = []
    for subject, text in collect_texts(bundle, briefing, decision_pkg):
        low = text.lower()
        hit = next((p for p in _OPTIMISM_PHRASES if p in low), None)
        if hit is None:
            continue
        for c in declining_profit:
            out.append(Contradiction(
                kind="optimistic_narrative_despite_declining_profit",
                message=f"{subject} describes \"{hit}\" while {c.name} is declining — profit "
                        f"erosion contradicts an unqualified positive narrative.",
                subjects=(c.id,), severity="high"))
    return out


def detect_contradictions(bundle, adapter, *, briefing=None, decision_pkg=None) -> list[Contradiction]:
    """Every contradiction either check finds. Empty (never fabricated) when the adapter/pack is
    unavailable or no narrative text/KPI pair trips either check."""
    return (_inverse_pair_contradictions(bundle, adapter)
            + _narrative_optimism_contradictions(bundle, briefing, decision_pkg, adapter))
