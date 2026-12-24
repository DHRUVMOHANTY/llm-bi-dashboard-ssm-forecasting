"""
Semantic enrichment (Phase 43) — the conceptual layer.

``enrich_model(model)`` reads a fully-built :class:`SemanticModel` and returns a
:class:`DomainProfile`: the inferred business domain, per-column concept annotations, the
domain's preferred KPI concepts, and the vocabulary for narrative grounding.

It is **additive and optional**: the structural pipeline (discovery → ranking → narrative)
is unchanged and works with no enrichment at all. When present, enrichment is read to
*reinforce* ranking (43C) and *re-phrase* narrative (43E) — never to override governance.

Entry points:
  * :func:`enrich_model`        — model → DomainProfile (attached as ``model.enrichment``)
  * :func:`domain_kpi_boost`    — ranking nudge for a measure (metric_intelligence reads this)
  * :func:`ground_narrative`    — re-phrase a narrative authority in domain language
"""

from __future__ import annotations

from semantic_model.models import SemanticModel

from .column_roles import annotate_columns
from .domain_detect import detect_domain
from .knowledge_bridge import consult_knowledge
from .kpi_library import domain_concept, domain_kpi_boost
from .models import ColumnAnnotation, ConceptRole, DomainProfile
from .narrative_ground import ground_narrative

__all__ = [
    "enrich_model", "annotate_columns", "detect_domain",
    "domain_kpi_boost", "domain_concept", "ground_narrative",
    "DomainProfile", "ColumnAnnotation", "ConceptRole",
]


def enrich_model(model: SemanticModel) -> DomainProfile:
    """Annotate columns, detect the domain, and return the DomainProfile.

    Pure function of the model. Never raises into the caller — on any failure it returns a
    safe generic profile so generation proceeds exactly as it did before Phase 43.
    """
    try:
        annotations = annotate_columns(model)
        profile = detect_domain(model, annotations)
        # Phase 48C — additive EKL enrichment (never overrides a confident legacy decision;
        # flag-gated; fully fail-safe). Returns the legacy profile unchanged on any issue.
        return consult_knowledge(model, profile)
    except Exception:  # enrichment must never break model building
        return DomainProfile(domain="generic", label="Business Performance", confidence=0.0,
                             signals=["enrichment error — fell back to generic"])
