"""
Phase 39.5 — ownership assignment.

Maps a decision/action to one of a fixed set of owner types from the SHAPE of the action verb
and the archetype. Honest by rule (39.12): when the owner is genuinely unclear it returns
Leadership — it never invents a department that the data cannot justify. Leadership always
sponsors; the returned owner is the team that runs it day-to-day.
"""
from __future__ import annotations

from .models import (
    FINANCE, LEADERSHIP, MARKETING, OPERATIONS, PRODUCT, SALES, STRATEGY,
)

# (substring in the action/decision text) → owner. Order matters: first match wins.
_RULES = [
    (("acquisition", "acquire", "new market", "expansion", "channel", "campaign", "demand"), MARKETING),
    (("growth engine", "diversif", "new segment", "strategic", "portfolio", "restructure"), STRATEGY),
    (("double-fund", "double down", "scale the", "sales", "pipeline", "conversion", "deal"), SALES),
    (("optimis", "optimize", "efficiency", "cost", "operational", "process", "supply"), OPERATIONS),
    (("product", "feature", "roadmap", "retention", "engagement"), PRODUCT),
    (("margin", "pricing", "profit", "capital", "budget"), FINANCE),
]


def owner_for(text: str, archetype: str = "") -> str:
    low = (text or "").lower()
    for keys, owner in _RULES:
        if any(k in low for k in keys):
            return owner
    # archetype fallbacks — still principled, still from a fixed set
    if archetype in ("controlled_decline", "structural_risk", "turnaround_required"):
        return LEADERSHIP
    if archetype in ("growth_concentration", "growth_acceleration"):
        return SALES
    if archetype == "strategic_stagnation":
        return STRATEGY
    return LEADERSHIP            # 39.12 — unclear ⇒ Leadership, never a fabricated department


def plan_owner(decision: str, archetype: str, actions) -> str:
    """The single owning team for the plan: the most common action owner, else the decision's."""
    if actions:
        counts: dict[str, int] = {}
        for a in actions:
            counts[a.owner] = counts.get(a.owner, 0) + 1
        # the non-Leadership team that runs the most actions, else Leadership
        ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        for owner, _ in ranked:
            if owner != LEADERSHIP:
                return owner
    return owner_for(decision, archetype)
