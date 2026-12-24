"""
Knowledge Coverage Analysis (Phase 49, Part 1).

A deterministic coverage engine that measures how *complete* a knowledge pack is — turning a pack
from "a folder of JSON" into an asset with a coverage score. Pure function of the pack; no schema,
no AI, no randomness.

For every pack it reports concept counts, the sub-coverages the brief names (alias / KPI /
dimension / narrative / relationship / inheritance), the set of *unknown* concepts (referenced by
the pack but never defined), and a single weighted **overall coverage** in [0, 1].
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..loader import KnowledgeStore, get_store
from ..models import KnowledgePack

_NARRATIVE_FIELDS = ("subject_singular", "subject_plural", "metric_noun", "actor_terms")

# Weights for the overall coverage score (sum = 1.0). Concept completeness and the business
# meaning carry the most — a pack with named-but-empty concepts is not real knowledge.
_WEIGHTS = {
    "concept_completeness": 0.22,
    "alias": 0.14,
    "meaning": 0.18,
    "kpi": 0.12,
    "dimension": 0.10,
    "narrative": 0.10,
    "relationship": 0.08,
    "inheritance": 0.06,
}


def _ratio(num: int, den: int, *, empty: float = 1.0) -> float:
    """num/den, with an explicit value when there's nothing to measure (default: vacuously full)."""
    return round(num / den, 4) if den else empty


@dataclass
class CoverageReport:
    pack: str
    domain: str
    total_concepts: int
    own_concepts: int
    inherited_concepts: int
    complete_concepts: int
    unknown_concepts: list[str]
    alias_coverage: float
    alias_density: float
    meaning_coverage: float
    kpi_coverage: float
    dimension_coverage: float
    narrative_coverage: float
    relationship_coverage: float
    inheritance_coverage: float
    components: dict[str, float] = field(default_factory=dict)
    overall_coverage: float = 0.0

    @property
    def overall_pct(self) -> int:
        return round(self.overall_coverage * 100)

    def to_dict(self) -> dict:
        return {
            "pack": self.pack, "domain": self.domain,
            "totalConcepts": self.total_concepts,
            "ownConcepts": self.own_concepts,
            "inheritedConcepts": self.inherited_concepts,
            "completeConcepts": self.complete_concepts,
            "unknownConcepts": self.unknown_concepts,
            "aliasCoverage": self.alias_coverage,
            "aliasDensity": self.alias_density,
            "kpiCoverage": self.kpi_coverage,
            "dimensionCoverage": self.dimension_coverage,
            "narrativeCoverage": self.narrative_coverage,
            "relationshipCoverage": self.relationship_coverage,
            "meaningCoverage": self.meaning_coverage,
            "inheritanceCoverage": self.inheritance_coverage,
            "components": self.components,
            "overallCoverage": self.overall_coverage,
            "overallPct": self.overall_pct,
        }


def referenced_concept_ids(pack: KnowledgePack) -> set[str]:
    """Every concept id the pack *points at* from its kpis / dimensions / relationships /
    synonyms / related links — the basis for finding 'unknown' (referenced-but-undefined) ids."""
    ids: set[str] = set()
    for k in pack.kpis:
        if k.get("concept"):
            ids.add(k["concept"])
        ids.update(k.get("related_dimensions", []) or [])
    for d in pack.dimensions:
        if d.get("concept"):
            ids.add(d["concept"])
        ids.update(d.get("hierarchy", []) or [])
    for r in pack.relationships:
        ids.update(x for x in (r.get("from"), r.get("to")) if x)
    for rule in pack.business_rules:
        if rule.get("concept"):
            ids.add(rule["concept"])
    for t in pack.glossary:
        if t.get("concept"):
            ids.add(t["concept"])
    for c in pack.concepts.values():
        ids.update(c.related)
    ids.update(pack.synonyms.values())
    return {i for i in ids if i}


def _is_complete(c) -> bool:
    return bool(c.meaning.strip()) and bool(c.aliases) and bool(c.concept_role)


def coverage_for(pack: KnowledgePack) -> CoverageReport:
    concepts = list(pack.concepts.values())
    total = len(concepts)
    own = [c for c in concepts if c.source_module == "own"]
    inherited = total - len(own)

    measures = [c for c in concepts if c.entity_type == "measure"]
    dims = [c for c in concepts if c.entity_type == "dimension"]
    own_business = [c for c in own if c.entity_type in ("measure", "dimension")]

    # unknown = referenced anywhere but not defined in the effective set
    unknown = sorted(referenced_concept_ids(pack) - set(pack.concepts))

    complete = sum(1 for c in concepts if _is_complete(c))
    with_alias = sum(1 for c in concepts if c.aliases)
    with_meaning = sum(1 for c in concepts if c.meaning.strip())
    alias_total = sum(len(c.aliases) for c in concepts)

    kpi_concepts = {k.get("concept") for k in pack.kpis if k.get("concept")}
    dim_concepts = {d.get("concept") for d in pack.dimensions if d.get("concept")}
    rel_participants = {x for r in pack.relationships
                        for x in (r.get("from"), r.get("to")) if x}

    narrative_present = sum(1 for f in _NARRATIVE_FIELDS if pack.narratives.get(f))

    alias_coverage = _ratio(with_alias, total)
    meaning_coverage = _ratio(with_meaning, total)
    kpi_coverage = _ratio(len([m for m in measures if m.id in kpi_concepts]), len(measures))
    dimension_coverage = _ratio(len([d for d in dims if d.id in dim_concepts]), len(dims))
    narrative_coverage = _ratio(narrative_present, len(_NARRATIVE_FIELDS))
    relationship_coverage = _ratio(
        len([c for c in own_business if c.id in rel_participants]), len(own_business))
    inheritance_coverage = 1.0 if (pack.inherits and inherited > 0) else 0.0
    concept_completeness = _ratio(complete, total)

    components = {
        "concept_completeness": concept_completeness,
        "alias": alias_coverage,
        "meaning": meaning_coverage,
        "kpi": kpi_coverage,
        "dimension": dimension_coverage,
        "narrative": narrative_coverage,
        "relationship": relationship_coverage,
        "inheritance": inheritance_coverage,
    }
    overall = round(sum(_WEIGHTS[k] * v for k, v in components.items()), 4)

    return CoverageReport(
        pack=pack.key, domain=pack.domain,
        total_concepts=total, own_concepts=len(own), inherited_concepts=inherited,
        complete_concepts=complete, unknown_concepts=unknown,
        alias_coverage=alias_coverage,
        alias_density=round(alias_total / total, 2) if total else 0.0,
        meaning_coverage=meaning_coverage,
        kpi_coverage=kpi_coverage, dimension_coverage=dimension_coverage,
        narrative_coverage=narrative_coverage, relationship_coverage=relationship_coverage,
        inheritance_coverage=inheritance_coverage,
        components=components, overall_coverage=overall)


def coverage_for_all(store: KnowledgeStore | None = None) -> list[CoverageReport]:
    store = store or get_store()
    return [coverage_for(p) for p in sorted(store.all_packs(), key=lambda p: p.key)]
