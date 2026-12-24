"""
Canonical direction — the ONE dataset-agnostic mapping.

Every governed package carries exactly one archetype (Phase 36 Narrative Authority). That
archetype — not the dataset, not a per-engine recompute — decides the canonical DIRECTION of
the headline metric: is the business growing, declining, flat, or is the evidence insufficient
to say? Every surface's prose must conform to this one direction.

This is the entire dataset-specific logic of the governance layer: a 7-row lookup table that is
identical for Chinook, Northwind, Superstore and any CSV uploaded tomorrow.
"""
from __future__ import annotations

FLAT, UP, DOWN, NONE = "flat", "up", "down", "none"

# archetype (Phase 36 taxonomy) → canonical direction of the headline metric
_ARCHETYPE_DIRECTION = {
    "growth_acceleration": UP,
    "growth_concentration": UP,
    "strategic_stagnation": FLAT,
    "mixed_picture": FLAT,          # "no single driver" ⇒ no net direction to assert
    "controlled_decline": DOWN,
    "turnaround_required": DOWN,
    "structural_risk": DOWN,
}


def direction_for(authority=None, *, insufficient: bool = False) -> str:
    """The canonical direction for this package. Insufficient evidence ⇒ NONE (assert nothing)."""
    if insufficient:
        return NONE
    archetype = (getattr(authority, "archetype", None) or "").strip().lower()
    return _ARCHETYPE_DIRECTION.get(archetype, FLAT)
