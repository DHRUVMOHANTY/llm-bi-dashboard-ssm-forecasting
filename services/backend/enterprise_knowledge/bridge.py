"""
Compatibility Bridge (Phase 48B) — the load-bearing guarantee.

The EKL speaks an open, growing vocabulary of business concepts. Everything downstream
(``metric_intelligence``, ``query_dashboard``, the narrators) speaks the closed
``semantic_enrichment.models.ConceptRole`` enum via today's ``DomainProfile``. This module is
the only place the two meet:

  • :func:`is_valid_role` — the guardian. A concept whose ``concept_role`` is NOT a real
    ``ConceptRole`` can never be projected, so a malformed pack can never push an unknown role
    into the untouched downstream. (Validation, A10, enforces this offline too.)
  • :func:`to_domain_profile_dict` — projects a :class:`KnowledgeProfile` into the exact dict
    shape today's consumers already read, so the EKL can later replace ``enrich_model`` with
    zero downstream edits.
"""

from __future__ import annotations

from semantic_enrichment.models import ConceptRole

from .models import KnowledgePack, KnowledgeProfile

# The closed set the bridge will project to. The guardian checks against this.
CONCEPT_ROLE_VALUES: frozenset[str] = frozenset(r.value for r in ConceptRole)


def is_valid_role(role: str | None) -> bool:
    return role in CONCEPT_ROLE_VALUES


def to_domain_profile_dict(profile: KnowledgeProfile, pack: KnowledgePack | None) -> dict:
    """Project to a legacy-DomainProfile-compatible dict (read by existing consumers)."""
    nar = pack.narratives if pack else {}

    # measure_name → concept role, only for resolved measure-kind columns with a valid role.
    measure_concepts: dict[str, str] = {}
    kpi_concepts: list[str] = []
    for m in profile.resolved_mappings():
        if not is_valid_role(m.concept_role):
            continue
        concept = pack.concepts.get(m.concept_id) if pack else None
        if concept and concept.entity_type == "measure":
            measure_concepts[m.column] = m.concept_role
            if m.concept_role not in kpi_concepts:
                kpi_concepts.append(m.concept_role)

    return {
        "domain": profile.domain,
        "label": profile.label,
        "confidence": round(profile.confidence, 2),
        "isConfident": profile.is_confident,
        "signals": profile.signals,
        "kpiConcepts": kpi_concepts,
        "actorTerms": list(nar.get("actor_terms", [])),
        "subjectSingular": nar.get("subject_singular", "the business"),
        "subjectPlural": nar.get("subject_plural", "operations"),
        "metricNoun": nar.get("metric_noun", "performance"),
        "measureConcepts": measure_concepts,
        "alternatives": [{"domain": d, "score": s}
                         for d, s in (profile.resolved.alternatives if profile.resolved else [])],
        "source": "enterprise_knowledge",
    }
