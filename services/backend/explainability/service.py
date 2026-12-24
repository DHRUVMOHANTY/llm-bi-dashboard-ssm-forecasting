"""
Unified Explainability — the service (Phase 54I).

``build_explainability(adapter)`` is the ONE place provenance is assembled. It consumes the request's
Business Context **through the read-only Narrative Adapter** (Phase 54B) — the same single context
Phase 54H builds once per request — and returns one immutable :class:`Explainability` object exposing
every provenance field.

Consumers do not each re-derive provenance: they reference this one object. The adapter is consulted
via its public interfaces only (duck-typed — no EKL import), so this layer stays decoupled and cannot
mutate the context, resolution, or any surface. If the adapter is unavailable (flag off /
low-confidence schema) an **inert** object is returned and the runtime is byte-identical.
"""

from __future__ import annotations

from .models import Explainability


def build_explainability(adapter) -> Explainability:
    """Assemble the one unified provenance object from the Narrative Adapter. Returns an inert
    object when the adapter is absent, disabled or unavailable (→ byte-identical runtime).

    Read-only and deterministic: every field is lifted from the adapter's authored projection; the
    layer generates no explanation, scores nothing, and touches neither the context nor any surface.
    """
    if adapter is None or not getattr(adapter, "is_available", False):
        return Explainability.inert()

    domain = adapter.business_domain()
    expl = adapter.explainability()
    dom = domain.to_dict() if domain else {}
    ex = expl.to_dict() if expl else {}

    kpis = [k.to_dict() for k in adapter.resolved_kpis()]
    reasoning = [r.to_dict() for r in adapter.executive_reasoning()]
    rules = [r.to_dict() for r in adapter.business_rules()]
    relationships = [r.to_dict() for r in adapter.relationships()]
    decisions = [d.to_dict() for d in adapter.executive_decisions()]
    # business events ride the authored-decision channel (each carries a sourceEvent + lineage)
    events = [d for d in decisions if d.get("sourceEvent")]
    # distinct concept ids behind the resolved KPIs (deterministic order)
    concepts = tuple(sorted({k.get("conceptId") for k in kpis if k.get("conceptId")}))

    pack = (dom.get("lineage") or {}).get("knowledgePack", "") or ""
    business_unit = pack.split("/")[-1] if pack else ""

    return Explainability(
        available=True,
        knowledge_pack=pack,
        business_unit=business_unit,
        domain=dom.get("domain", "") or "",
        resolution_method=dom.get("confidenceMethod", "") or "",
        confidence=float(adapter.confidence() or 0.0),
        concepts=concepts,
        kpis=tuple(kpis),
        business_rules=tuple(rules),
        executive_reasoning=tuple(reasoning),
        executive_decisions=tuple(decisions),
        relationships=tuple(relationships),
        business_events=tuple(events),
        lineage_index=tuple((k, v) for k, v in (ex.get("lineageIndex") or {}).items()),
        resolution_trace=tuple(ex.get("resolutionTrace") or []),
        inheritance_trace=tuple(ex.get("inheritanceTrace") or []),
    )
