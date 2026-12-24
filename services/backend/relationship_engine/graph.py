"""
Graph assembly — wraps detected relationships with the structural intelligence the
query planner consumes: snowflake/self-reference hierarchies and fan-trap risk.

* **Hierarchy** — a parent→child chain of *tables*. A self-referencing key
  (``categories.parent_category_id`` → ``categories.id``) is an org/category tree;
  a chain of N:1 hops through dimension tables is a snowflaked hierarchy.
* **Fan-trap** — a table sitting on the *one* side of two or more separate facts.
  Aggregating a measure across such a join can double-count; the planner must use
  symmetric aggregates / sub-queries there (the classic LookML "fan-out" hazard).
"""

from __future__ import annotations

from collections import defaultdict

from data_connectors.models import SourceDescriptor
from schema_discovery.models import SemanticTableProfile

from .detector import detect_relationships
from .models import Cardinality, Hierarchy, Relationship, RelationshipGraph


def build_relationship_graph(
    source: SourceDescriptor,
    profiles: list[SemanticTableProfile],
) -> RelationshipGraph:
    relationships = detect_relationships(source, profiles)
    return RelationshipGraph(
        relationships=relationships,
        hierarchies=_detect_hierarchies(relationships),
        fan_trap_tables=_detect_fan_traps(relationships),
    )


def _detect_hierarchies(rels: list[Relationship]) -> list[Hierarchy]:
    hierarchies: list[Hierarchy] = []

    # Self-reference: a relationship whose two endpoints are the same table.
    for r in rels:
        if r.from_table == r.to_table and r.is_active:
            hierarchies.append(Hierarchy(
                name=f"{r.from_table}_tree",
                levels=[r.to_table, r.from_table],
                basis="self_reference",
            ))

    # Snowflake chains: parent that itself is a child of another (N:1 → N:1).
    parent_of: dict[str, str] = {}
    for r in rels:
        if r.is_active and r.cardinality is Cardinality.MANY_TO_ONE and r.from_table != r.to_table:
            parent_of.setdefault(r.from_table, r.to_table)
    for child in parent_of:
        chain = [child]
        node = child
        seen = {child}
        while node in parent_of and parent_of[node] not in seen:
            node = parent_of[node]
            chain.append(node)
            seen.add(node)
        if len(chain) >= 3:  # only multi-hop chains are interesting hierarchies
            hierarchies.append(Hierarchy(
                name=f"{chain[-1]}_snowflake",
                levels=list(reversed(chain)),
                basis="snowflake",
            ))
    return _dedupe_hierarchies(hierarchies)


def _detect_fan_traps(rels: list[Relationship]) -> list[str]:
    # Count, per parent table, how many distinct child tables point at it via N:1.
    children_of: dict[str, set[str]] = defaultdict(set)
    for r in rels:
        if r.is_active and r.cardinality is Cardinality.MANY_TO_ONE and r.from_table != r.to_table:
            children_of[r.to_table].add(r.from_table)
    return sorted(parent for parent, kids in children_of.items() if len(kids) >= 2)


def _dedupe_hierarchies(items: list[Hierarchy]) -> list[Hierarchy]:
    seen: set[tuple] = set()
    out: list[Hierarchy] = []
    for h in items:
        key = (h.basis, tuple(h.levels))
        if key not in seen:
            seen.add(key)
            out.append(h)
    return out
