"""
Phase 36 — Executive Narrative Unification.

One business, one narrative, one archetype, one headline, one decision — across the
dashboard, presentation and memo. A narrative GOVERNANCE layer that consumes the existing
intelligence (Phase 35 EntityRootCause, InsightGraph/decision hints) and forbids any surface
from telling a different story. No new analytics.

  narrative_authority — NarrativeAuthority + the 7-archetype taxonomy + CanonicalDecision +
                        build_narrative_authority (stasis governance + headline quality)
  governance          — apply_narrative_authority (stamp all surfaces) + audit_narrative
"""
from __future__ import annotations

from .narrative_authority import (
    NarrativeAuthority, CanonicalDecision, build_narrative_authority, is_allowed,
    GROWTH_ACCELERATION, GROWTH_CONCENTRATION, STRATEGIC_STAGNATION, MIXED_PICTURE,
    CONTROLLED_DECLINE, TURNAROUND_REQUIRED, STRUCTURAL_RISK,
)
from .governance import (
    apply_narrative_authority, audit_narrative, NarrativeConsistencyReport,
    apply_to_dashboard, apply_to_presentation, apply_to_memo,
)

__all__ = [
    "NarrativeAuthority", "CanonicalDecision", "build_narrative_authority", "is_allowed",
    "GROWTH_ACCELERATION", "GROWTH_CONCENTRATION", "STRATEGIC_STAGNATION", "MIXED_PICTURE",
    "CONTROLLED_DECLINE", "TURNAROUND_REQUIRED", "STRUCTURAL_RISK",
    "apply_narrative_authority", "audit_narrative", "NarrativeConsistencyReport",
    "apply_to_dashboard", "apply_to_presentation", "apply_to_memo",
]
