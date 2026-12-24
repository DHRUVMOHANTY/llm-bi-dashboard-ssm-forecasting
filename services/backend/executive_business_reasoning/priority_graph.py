"""
Phase 69, Module 2 — KPI Priority Hierarchy.

Every authored measure concept gets a Primary/Secondary/Supporting/Diagnostic tier — but the tier
is DERIVED from the SAME authored ``importance`` float every other engine already consults (the
v2.0 audit's own explicit conclusion in ``DOMAIN_ANALYTICS_QUALITY_REPORT.md``: a parallel ordering
construct on top of an already-consulted scalar would recreate the "multiple competing ranking
systems" anti-pattern v2.0 fixed). The Primary/Secondary boundary reuses
``executive_metric_intelligence.classifier``'s own EXECUTIVE/BUSINESS importance thresholds so this
hierarchy can never disagree with the headline gate about where the line sits.
"""
from __future__ import annotations

from ._common import pack_for, resolve_concept
from .models import TIER_DIAGNOSTIC, TIER_PRIMARY, TIER_SECONDARY, TIER_SUPPORTING, KPIPriority

try:
    from executive_metric_intelligence.classifier import _BUSINESS_IMPORTANCE, _EXEC_IMPORTANCE
except Exception:                                       # pragma: no cover — defensive only
    _EXEC_IMPORTANCE, _BUSINESS_IMPORTANCE = 0.75, 0.55

_SUPPORTING_IMPORTANCE = 0.40


def tier_for_importance(importance: float) -> str:
    if importance >= _EXEC_IMPORTANCE:
        return TIER_PRIMARY
    if importance >= _BUSINESS_IMPORTANCE:
        return TIER_SECONDARY
    if importance >= _SUPPORTING_IMPORTANCE:
        return TIER_SUPPORTING
    return TIER_DIAGNOSTIC


def build_priority_hierarchy(adapter) -> list[KPIPriority]:
    """Every authored measure concept in the resolved domain, tiered. Empty when unavailable."""
    pack = pack_for(adapter)
    if pack is None:
        return []
    out = []
    for cid, concept in pack.concepts.items():
        if concept.entity_type != "measure":
            continue
        out.append(KPIPriority(concept_id=cid, name=concept.name,
                                tier=tier_for_importance(concept.importance),
                                importance=concept.importance))
    return sorted(out, key=lambda p: (-p.importance, p.concept_id))


def tier_for_metric(name: str, adapter) -> str | None:
    """The tier for an arbitrary metric name (Finding.column, Driver.metric, …) — None when the
    metric doesn't resolve to an authored concept."""
    concept = resolve_concept(name, adapter)
    if concept is None:
        return None
    return tier_for_importance(concept.importance)
