"""
Knowledge Quality Score (Phase 49, Part 2).

Deterministic quality metrics over a knowledge pack — distinct from *coverage* (how much is
authored) in that quality measures how *well* it is authored: completeness of each concept, alias
density, business-meaning depth, relationship integrity, validation health, embedding availability,
and inheritance usage. No AI, no subjective judgement; the same pack always scores the same.

The overall score is reported 0–100.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..checks import RELATIONSHIP_TYPES, errors, validate_pack
from ..embedding import default_provider
from ..loader import KnowledgeStore, get_store
from ..models import KnowledgePack

_MEANING_MIN_CHARS = 12   # a real business definition, not a stub

_WEIGHTS = {
    "concept_completeness": 0.25,
    "alias_density": 0.12,
    "meaning_completeness": 0.20,
    "relationship_integrity": 0.13,
    "validation_health": 0.20,
    "embedding_availability": 0.04,
    "inheritance_usage": 0.06,
}


def _clamp(x: float) -> float:
    return round(max(0.0, min(1.0, x)), 4)


@dataclass
class QualityReport:
    pack: str
    domain: str
    concept_completeness: float
    alias_density: float
    meaning_completeness: float
    relationship_integrity: float
    validation_health: float
    embedding_availability: float
    inheritance_usage: float
    validation_errors: int
    validation_warnings: int
    components: dict[str, float] = field(default_factory=dict)
    overall_quality: float = 0.0   # 0–100

    def to_dict(self) -> dict:
        return {
            "pack": self.pack, "domain": self.domain,
            "conceptCompleteness": self.concept_completeness,
            "aliasDensity": self.alias_density,
            "meaningCompleteness": self.meaning_completeness,
            "relationshipIntegrity": self.relationship_integrity,
            "validationHealth": self.validation_health,
            "embeddingAvailability": self.embedding_availability,
            "inheritanceUsage": self.inheritance_usage,
            "validationErrors": self.validation_errors,
            "validationWarnings": self.validation_warnings,
            "components": self.components,
            "overallQuality": self.overall_quality,
        }


def quality_for(pack: KnowledgePack, store: KnowledgeStore | None = None) -> QualityReport:
    store = store or get_store()
    concepts = list(pack.concepts.values())
    total = len(concepts) or 1

    # concept completeness — all of meaning/alias/role/polarity/importance present
    fully = sum(1 for c in concepts
                if c.meaning.strip() and c.aliases and c.concept_role
                and c.polarity and c.importance > 0)
    concept_completeness = _clamp(fully / total)

    # alias density — average aliases per concept, normalised so ≥3 aliases ≈ full
    alias_density_raw = sum(len(c.aliases) for c in concepts) / total
    alias_density = _clamp(alias_density_raw / 3.0)

    # business meaning — definitions of real length, not stubs
    meaning_completeness = _clamp(
        sum(1 for c in concepts if len(c.meaning.strip()) >= _MEANING_MIN_CHARS) / total)

    # relationship integrity — every relationship resolves and uses a known type; 1.0 when none
    rels = pack.relationships
    cids = set(pack.concepts)
    if rels:
        good = sum(1 for r in rels
                   if r.get("from") in cids and r.get("to") in cids
                   and (not r.get("type") or r.get("type") in RELATIONSHIP_TYPES))
        relationship_integrity = _clamp(good / len(rels))
    else:
        relationship_integrity = 1.0

    # validation health — 0 if any error; else degrade gently with warnings
    issues = validate_pack(pack, set(store.core_modules()))
    n_err = len(errors(issues))
    n_warn = len(issues) - n_err
    validation_health = 0.0 if n_err else _clamp(1.0 - 0.08 * n_warn)

    # embedding availability — honest: NullProvider → 0.0 (expected in this build)
    embedding_availability = 1.0 if default_provider().available else 0.0

    # inheritance usage — does the pack actually reuse shared core concepts?
    inheritance_usage = 1.0 if (pack.inherits and
                                any(c.source_module != "own" for c in concepts)) else 0.0

    components = {
        "concept_completeness": concept_completeness,
        "alias_density": alias_density,
        "meaning_completeness": meaning_completeness,
        "relationship_integrity": relationship_integrity,
        "validation_health": validation_health,
        "embedding_availability": embedding_availability,
        "inheritance_usage": inheritance_usage,
    }
    overall = round(100 * sum(_WEIGHTS[k] * v for k, v in components.items()), 1)

    return QualityReport(
        pack=pack.key, domain=pack.domain,
        concept_completeness=concept_completeness, alias_density=alias_density,
        meaning_completeness=meaning_completeness,
        relationship_integrity=relationship_integrity, validation_health=validation_health,
        embedding_availability=embedding_availability, inheritance_usage=inheritance_usage,
        validation_errors=n_err, validation_warnings=n_warn,
        components=components, overall_quality=overall)


def quality_for_all(store: KnowledgeStore | None = None) -> list[QualityReport]:
    store = store or get_store()
    return [quality_for(p, store) for p in sorted(store.all_packs(), key=lambda p: p.key)]
