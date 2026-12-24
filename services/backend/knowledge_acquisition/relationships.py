"""
Relationship Discovery (Phase 50, Part 3).

Two kinds, kept deliberately distinct:

  • **structural** — database relationships from foreign keys (child ▸ parent). Evidence for entity
    hierarchy/ownership; surfaced to the reviewer but NOT written into the knowledge graph.
  • **business**  — concept-to-concept relationships (e.g. quantity *drives* revenue), inferred
    deterministically from the *roles* of the concepts the draft actually contains. These go into
    ``relationships.json`` as advisory business knowledge.

Inheritance opportunities (which ``core/`` modules to inherit) are discovered during concept
extraction; this module reads them to wire business relationships across inherited concepts too.
"""

from __future__ import annotations

import enterprise_knowledge as ek

from .extract import Extraction
from .models import AnalyzedSchema, DraftRelationship

# (from_role, to_role, type, description) — applied when BOTH roles exist among the draft's
# concepts (own or inherited). Deterministic, advisory, never used for SQL.
_BUSINESS_RULES: list[tuple[str, str, str, str]] = [
    ("quantity", "revenue", "drives", "Higher volume increases revenue."),
    ("throughput", "revenue", "drives", "Higher throughput supports revenue."),
    ("discount", "revenue", "reduces", "Discounts reduce realised revenue."),
    ("revenue", "profit", "drives", "Revenue is the basis of profit."),
    ("cost", "profit", "reduces", "Higher cost reduces profit."),
    ("utilization", "throughput", "drives", "Higher utilization lifts throughput."),
    ("inventory", "quantity", "affects", "Inventory availability affects volume sold."),
    ("retention", "revenue", "drives", "Better retention sustains revenue."),
]


def _role_to_id(extraction: Extraction) -> dict[str, str]:
    """Map each business role to a representative concept id present in the draft (own first,
    then inherited core concepts), so business relationships reference real, effective ids."""
    role_to_id: dict[str, str] = {}
    for c in extraction.concepts:                       # own concepts win
        role_to_id.setdefault(c.concept_role, c.id)
    core = ek.get_store().core_modules()
    for mod in extraction.inherits:
        for cc in core.get(mod, []):
            role_to_id.setdefault(cc.concept_role, cc.id)
    return role_to_id


def discover(analyzed: AnalyzedSchema, extraction: Extraction) -> list[DraftRelationship]:
    rels: list[DraftRelationship] = []

    # structural (FK) — entity-level, surfaced for review only
    for child, parent, fk in analyzed.structural_relationships:
        rels.append(DraftRelationship(
            source=child, target=parent, type="part_of", kind="structural",
            description=f"{child} references {parent} via {fk}.",
            confidence=0.9, evidence=[f"foreign key {child}.{fk} → {parent}"]))

    # business — concept-level, deterministic from roles present
    role_to_id = _role_to_id(extraction)
    seen: set[tuple[str, str]] = set()
    for r_from, r_to, rtype, desc in _BUSINESS_RULES:
        a, b = role_to_id.get(r_from), role_to_id.get(r_to)
        if a and b and a != b and (a, b) not in seen:
            seen.add((a, b))
            rels.append(DraftRelationship(
                source=a, target=b, type=rtype, kind="business", description=desc,
                confidence=0.7, evidence=[f"{r_from} → {r_to} (both present in draft)"]))
    return rels


def business_relationships(rels: list[DraftRelationship]) -> list[DraftRelationship]:
    return [r for r in rels if r.kind == "business"]


def structural_relationships(rels: list[DraftRelationship]) -> list[DraftRelationship]:
    return [r for r in rels if r.kind == "structural"]
