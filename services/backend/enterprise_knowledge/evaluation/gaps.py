"""
Knowledge Gap Report (Phase 49, Part 4).

Pure deterministic analysis of where a pack is incomplete — and a ranked recommendation of where
future authoring should focus. No AI: every gap is derived mechanically from the pack's own
content and the validator output.

Gap categories (per the brief): unknown concepts, low-confidence (weakly-specified) concepts,
missing KPI definitions, missing narratives, missing relationships, duplicate aliases, unused
concepts.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..checks import validate_pack
from ..loader import KnowledgeStore, get_store
from ..models import KnowledgePack
from .coverage import _NARRATIVE_FIELDS, referenced_concept_ids

_WEAK_IMPORTANCE = 0.4   # below this, with ≤1 alias, a concept is weakly specified


@dataclass
class GapReport:
    pack: str
    domain: str
    unknown_concepts: list[str]
    low_confidence_concepts: list[str]
    missing_kpi_definitions: list[str]
    missing_narratives: list[str]
    missing_relationships: list[str]
    duplicate_aliases: list[str]
    unused_concepts: list[str]
    recommendations: list[str] = field(default_factory=list)

    @property
    def gap_count(self) -> int:
        return (len(self.unknown_concepts) + len(self.low_confidence_concepts)
                + len(self.missing_kpi_definitions) + len(self.missing_narratives)
                + len(self.missing_relationships) + len(self.duplicate_aliases)
                + len(self.unused_concepts))

    def to_dict(self) -> dict:
        return {
            "pack": self.pack, "domain": self.domain,
            "unknownConcepts": self.unknown_concepts,
            "lowConfidenceConcepts": self.low_confidence_concepts,
            "missingKpiDefinitions": self.missing_kpi_definitions,
            "missingNarratives": self.missing_narratives,
            "missingRelationships": self.missing_relationships,
            "duplicateAliases": self.duplicate_aliases,
            "unusedConcepts": self.unused_concepts,
            "gapCount": self.gap_count,
            "recommendations": self.recommendations,
        }


def gaps_for(pack: KnowledgePack, store: KnowledgeStore | None = None) -> GapReport:
    store = store or get_store()
    concepts = pack.concepts
    own = {cid: c for cid, c in concepts.items() if c.source_module == "own"}

    referenced = referenced_concept_ids(pack)
    unknown = sorted(referenced - set(concepts))

    # weakly specified own concepts (few aliases AND low importance)
    low_conf = sorted(cid for cid, c in own.items()
                      if len(c.aliases) <= 1 and c.importance < _WEAK_IMPORTANCE)

    # measures (any source) with no KPI definition
    kpi_concepts = {k.get("concept") for k in pack.kpis if k.get("concept")}
    missing_kpis = sorted(cid for cid, c in concepts.items()
                          if c.entity_type == "measure" and cid not in kpi_concepts)

    missing_narr = [f for f in _NARRATIVE_FIELDS if not pack.narratives.get(f)]

    # own business concepts not participating in any relationship
    rel_participants = {x for r in pack.relationships
                        for x in (r.get("from"), r.get("to")) if x}
    missing_rels = sorted(cid for cid, c in own.items()
                          if c.entity_type in ("measure", "dimension")
                          and cid not in rel_participants)

    # duplicate aliases surfaced by the validator
    dup_aliases = sorted({i.message for i in validate_pack(pack, set(store.core_modules()))
                          if "duplicate alias" in i.message})

    # unused concepts: defined but referenced by nothing (kpi/dim/rel/synonym/related/glossary)
    unused = sorted(cid for cid, c in own.items()
                    if cid not in referenced
                    and c.entity_type in ("measure", "dimension"))

    rec = _recommend(pack.key, unknown, missing_kpis, missing_narr, missing_rels,
                     low_conf, dup_aliases, unused)

    return GapReport(
        pack=pack.key, domain=pack.domain,
        unknown_concepts=unknown, low_confidence_concepts=low_conf,
        missing_kpi_definitions=missing_kpis, missing_narratives=missing_narr,
        missing_relationships=missing_rels, duplicate_aliases=dup_aliases,
        unused_concepts=unused, recommendations=rec)


def _recommend(key, unknown, missing_kpis, missing_narr, missing_rels,
               low_conf, dup_aliases, unused) -> list[str]:
    """Rank fixes by impact: correctness first (dup aliases, unknown refs), then headline value
    (KPIs, narrative), then connective tissue (relationships), then polish."""
    rec: list[str] = []
    if dup_aliases:
        rec.append(f"Resolve {len(dup_aliases)} duplicate alias(es) — they make resolution ambiguous.")
    if unknown:
        rec.append(f"Define {len(unknown)} referenced-but-missing concept(s): {', '.join(unknown[:5])}.")
    if missing_kpis:
        rec.append(f"Author KPI definitions for {len(missing_kpis)} measure(s) "
                   f"({', '.join(missing_kpis[:5])}) so they surface as headline metrics.")
    if missing_narr:
        rec.append(f"Complete the narrative vocabulary: missing {', '.join(missing_narr)}.")
    if missing_rels:
        rec.append(f"Add business relationships for {len(missing_rels)} unconnected concept(s).")
    if low_conf:
        rec.append(f"Strengthen {len(low_conf)} weakly-specified concept(s) with more aliases.")
    if unused:
        rec.append(f"Review {len(unused)} unused concept(s) — wire them into a KPI/dimension or remove.")
    if not rec:
        rec.append("No gaps detected — pack is complete on every measured dimension.")
    return rec


def gaps_for_all(store: KnowledgeStore | None = None) -> list[GapReport]:
    store = store or get_store()
    return [gaps_for(p, store) for p in sorted(store.all_packs(), key=lambda p: p.key)]
