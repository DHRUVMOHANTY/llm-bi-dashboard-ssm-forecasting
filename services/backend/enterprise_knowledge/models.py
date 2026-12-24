"""
Enterprise Knowledge Layer — data contracts (Phase 48B).

The EKL gives the platform *business vocabulary* before the structural pipeline runs:
it reads file-based knowledge packs (``knowledge/organizations/<org>/<bu>/``), resolves
the schema's domain, and maps each column to a known business **concept** — deterministically,
with a confidence and a reason for every mapping.

These are plain, serialisable contracts. Nothing here computes; the engine modules
(``loader``/``resolver``/``mapper``/``confidence``/``bridge``) operate over them.

CRITICAL — the Compatibility Bridge: every :class:`Concept` carries a ``concept_role`` that
MUST be a value of the existing ``semantic_enrichment.models.ConceptRole`` enum. That is what
lets the EKL's richer, open-vocabulary output project *down* to the exact shape today's
``DomainProfile`` consumers already read — so nothing downstream changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SchemaColumn:
    """One column the EKL is asked to resolve. ``role`` mirrors schema_discovery's
    ``SemanticRole`` (measure|dimension|time|identifier|…) when available — used only for the
    structural-agreement check, never required."""
    name: str
    role: str | None = None
    table: str | None = None


@dataclass
class SchemaInput:
    """The EKL's input: the extracted schema, decoupled from the connector layer."""
    columns: list["SchemaColumn"] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    org: str = "generic"


@dataclass(frozen=True)
class Concept:
    """One business concept, loaded from a pack's ``ontology.json``."""
    id: str
    name: str
    aliases: tuple[str, ...]
    meaning: str
    entity_type: str          # "measure" | "dimension" | "time"
    aggregation: str          # sum | avg | count | ratio | none
    unit: str
    polarity: str             # higher_is_better | lower_is_better | neutral
    importance: float         # 0–1
    concept_role: str         # MUST be a ConceptRole value (the bridge field)
    related: tuple[str, ...] = ()
    source_module: str = ""   # provenance: "own" or "core/finance" etc.

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "aliases": list(self.aliases),
            "meaning": self.meaning, "entityType": self.entity_type,
            "aggregation": self.aggregation, "unit": self.unit, "polarity": self.polarity,
            "importance": round(self.importance, 2), "conceptRole": self.concept_role,
            "related": list(self.related), "sourceModule": self.source_module,
        }


@dataclass
class KnowledgePack:
    """One business unit's effective knowledge — its own concepts plus everything it
    inherits from ``core/`` modules (already flattened by the loader)."""
    org: str
    business_unit: str
    domain: str
    label: str
    status: str = "approved"
    inherits: list[str] = field(default_factory=list)
    table_tokens: list[str] = field(default_factory=list)
    concepts: dict[str, Concept] = field(default_factory=dict)   # effective, by id
    own_concept_ids: set[str] = field(default_factory=set)
    synonyms: dict[str, str] = field(default_factory=dict)       # surface form → concept id
    narratives: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)
    # Authoring sections (Phase 48D) — advisory business content, loaded when present, validated
    # by `enterprise_knowledge.checks`. They enrich understanding but never drive SQL/governance.
    kpis: list[dict] = field(default_factory=list)               # kpis.json → [{id, concept, direction, …}]
    dimensions: list[dict] = field(default_factory=list)         # dimensions.json → [{id, concept, hierarchy, …}]
    relationships: list[dict] = field(default_factory=list)      # relationships.json → [{from, to, type, …}]
    business_rules: list[dict] = field(default_factory=list)     # business_rules.json → [{id, concept, severity, …}]
    glossary: list[dict] = field(default_factory=list)           # glossary.json → [{term, definition, concept?}]

    @property
    def key(self) -> str:
        return f"{self.org}/{self.business_unit}"

    @property
    def file_sections(self) -> dict[str, bool]:
        """Which authoring files this pack actually supplied — for completeness reporting."""
        return {
            "ontology.json": bool(self.concepts),
            "synonyms.json": bool(self.synonyms),
            "narratives.json": bool(self.narratives),
            "kpis.json": bool(self.kpis),
            "dimensions.json": bool(self.dimensions),
            "relationships.json": bool(self.relationships),
            "business_rules.json": bool(self.business_rules),
            "glossary.json": bool(self.glossary),
            "_meta.json": bool(self.meta),
        }


@dataclass
class ConceptMapping:
    """The result of resolving one column to a concept (or leaving it UNRESOLVED)."""
    column: str
    concept_id: str | None
    concept_role: str | None
    confidence: float
    method: str           # alias | token | embedding | structural | unresolved
    matched: str = ""     # the alias/token that matched, or similarity text
    reason: str = ""
    resolved: bool = False

    def to_dict(self) -> dict:
        return {
            "column": self.column, "conceptId": self.concept_id,
            "conceptRole": self.concept_role, "confidence": round(self.confidence, 2),
            "method": self.method, "matched": self.matched, "reason": self.reason,
            "resolved": self.resolved,
        }


@dataclass
class ResolvedDomain:
    """Which pack the resolver chose for a schema, and why."""
    org: str
    business_unit: str
    domain: str
    label: str
    confidence: float
    signals: list[str] = field(default_factory=list)
    alternatives: list[tuple[str, float]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "org": self.org, "businessUnit": self.business_unit, "domain": self.domain,
            "label": self.label, "confidence": round(self.confidence, 2),
            "signals": self.signals,
            "alternatives": [{"domain": d, "score": round(s, 2)} for d, s in self.alternatives],
        }


@dataclass
class KnowledgeProfile:
    """The EKL's output for a schema — a SUPERSET of today's DomainProfile.

    The bridge fields (``domain``/``label``/``confidence`` + per-column ``concept_role``)
    are what legacy consumers read; the rich ``mappings`` carry the open-vocabulary detail
    (business concept names, units, polarity) for new domain-aware behaviour.
    """
    org: str
    business_unit: str
    domain: str
    label: str
    confidence: float
    mappings: list[ConceptMapping] = field(default_factory=list)
    resolved: ResolvedDomain | None = None
    signals: list[str] = field(default_factory=list)

    @property
    def is_confident(self) -> bool:
        return self.confidence >= 0.45 and self.domain != "generic"

    def resolved_mappings(self) -> list[ConceptMapping]:
        return [m for m in self.mappings if m.resolved]

    def column_roles(self) -> dict[str, str]:
        """column → ConceptRole value — the bridge map legacy ranking can read in O(1)."""
        return {m.column: m.concept_role for m in self.mappings if m.resolved and m.concept_role}

    def to_dict(self) -> dict:
        return {
            "org": self.org, "businessUnit": self.business_unit, "domain": self.domain,
            "label": self.label, "confidence": round(self.confidence, 2),
            "isConfident": self.is_confident,
            "signals": self.signals,
            "columnRoles": self.column_roles(),
            "mappings": [m.to_dict() for m in self.mappings],
            "resolvedDomain": self.resolved.to_dict() if self.resolved else None,
        }
