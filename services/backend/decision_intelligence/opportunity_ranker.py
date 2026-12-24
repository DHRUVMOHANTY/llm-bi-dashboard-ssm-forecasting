"""
Phase 37.4 — Opportunity prioritisation.

Consumes the Phase 35 entity opportunities (already material-base-guarded by that engine — it
will never hand us a "Finland $1→$16" blip) and ranks them on growth / size / durability / risk
so the platform can say "#1 Opportunity: United Kingdom — fastest sustained growth, material
base, low concentration risk" instead of an unranked "UK grew 190%".

No new analytics: growth is parsed from the opportunity's own evidence string, size is read from
the entity's current value in the Phase 35 attributions, durability/risk come from the
opportunity kind + confidence. Empty in → empty out (no fabricated opportunities, 37.12).
"""
from __future__ import annotations

import re

from .models import OpportunityRank

_PCT = re.compile(r"([+-]?\d+(?:\.\d+)?)\s*%")
_MULT = re.compile(r"(\d+(?:\.\d+)?)\s*[x×]")


def _parse_growth_pct(evidence: str) -> float | None:
    if not evidence:
        return None
    m = _MULT.search(evidence)
    if m:
        return (float(m.group(1)) - 1.0) * 100.0
    m = _PCT.search(evidence)
    if m:
        return float(m.group(1))
    return None


def _entity_size(rc, entity: str, dimension: str) -> float | None:
    """Current value of the entity from the Phase 35 attributions (a real base, not a guess)."""
    for a in getattr(rc, "attributions", None) or []:
        if dimension and str(getattr(a, "dimension", "")).lower() != dimension.lower():
            continue
        for m in getattr(a, "members", None) or []:
            if str(getattr(m, "member", "")).lower() == entity.lower():
                return float(getattr(m, "current", 0.0) or 0.0)
    return None


def _max_member_value(rc) -> float:
    best = 0.0
    for a in getattr(rc, "attributions", None) or []:
        for m in getattr(a, "members", None) or []:
            best = max(best, float(getattr(m, "current", 0.0) or 0.0))
    return best


def rank_opportunities(rc, *, metric: str | None = None) -> list[OpportunityRank]:
    """Rank the entity opportunities on the bundle's EntityRootCause. [] when there are none."""
    opps = getattr(rc, "opportunities", None) or []
    if not opps:
        return []
    max_size = _max_member_value(rc)
    ranked: list[OpportunityRank] = []

    for o in opps:
        entity = getattr(o, "entity", "") or ""
        dimension = getattr(o, "dimension", "") or ""
        kind = getattr(o, "kind", "") or ""
        confidence = float(getattr(o, "confidence", 0.5) or 0.5)
        evidence = getattr(o, "evidence", "") or ""

        gpct = _parse_growth_pct(evidence)
        growth_score = min(10.0, abs(gpct) / 20.0) if gpct is not None else 5.0
        if kind == "fastest_growing":
            growth_score = min(10.0, growth_score + 1.0)

        size = _entity_size(rc, entity, dimension)
        size_score = round(min(10.0, (size / max_size) * 10.0), 2) if (size and max_size > 0) else 4.0

        # durability — resilient entities score high; a fast grower on a thin base is fragile.
        if kind == "most_resilient":
            durability_score = 8.0
        else:
            durability_score = min(10.0, 3.0 + confidence * 6.0)
            if size_score < 3.0:
                durability_score = min(durability_score, 5.0)   # thin base caps durability

        # risk — concentration is a fragility; a tiny base is also risky.
        risk_score = 7.0 if kind == "most_concentrated" else 3.5
        if size_score < 3.0:
            risk_score = max(risk_score, 6.0)

        base = (0.40 * growth_score + 0.25 * size_score + 0.25 * durability_score
                + 0.10 * (10.0 - risk_score))
        opportunity_score = round(base * (0.6 + 0.4 * confidence), 2)

        ranked.append(OpportunityRank(
            entity=entity, dimension=dimension, opportunity_score=opportunity_score,
            growth_score=round(growth_score, 2), size_score=size_score,
            durability_score=round(durability_score, 2), risk_score=round(risk_score, 2),
            confidence=confidence, reason=_reason(kind, growth_score, size_score, risk_score)))

    ranked.sort(key=lambda r: (-r.opportunity_score, -r.confidence, r.entity))
    for i, r in enumerate(ranked, 1):
        r.ranking = i
    return ranked


def _reason(kind: str, growth: float, size: float, risk: float) -> str:
    parts: list[str] = []
    if kind == "fastest_growing" or growth >= 6.0:
        parts.append("fastest sustained growth")
    if size >= 6.0:
        parts.append("material base")
    elif size < 3.0:
        parts.append("small base")
    if risk <= 4.0:
        parts.append("low concentration risk")
    elif risk >= 7.0:
        parts.append("concentration risk")
    return "; ".join(parts).capitalize() if parts else "Emerging signal on a material base"
