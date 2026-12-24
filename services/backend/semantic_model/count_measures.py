"""
Count-measure synthesis (Phase 22, slice 6.5).

Most "growth" questions are about *counts* — how many orders, customers, products — which
a transactional schema never stores as a column. This module synthesizes them from entity
metadata + the declared-FK graph, name-agnostically:

  * **Record Count** — COUNT over the primary fact's grain (e.g. order lines).
  * **Distinct Entity Count** — for every entity the fact (or an ancestor) references via a
    declared foreign key, COUNT(DISTINCT <fk column>): distinct Orders, Customers, Products…
    The FK column already lives on the child table, so no entity name is ever hardcoded.

These become first-class additive/semi-additive measures: Metric Intelligence assigns them
the COUNT role automatically, and Time Intelligence trends them (Order/Customer growth) with
no special-case logic. Declared FKs only (value-overlap inference is too noisy to count on).
"""

from __future__ import annotations

from relationship_engine.models import Cardinality, RelationshipBasis

from .models import FieldRef, Measure, MetricType, SemanticModel

_SAFE = {Cardinality.MANY_TO_ONE, Cardinality.ONE_TO_ONE}
# A count of a tiny fixed lookup (8 categories, 3 shippers) carries no growth signal —
# only count entities whose population can meaningfully vary over time.
_MIN_COUNTABLE_ROWS = 12


def synthesize_count_measures(model: SemanticModel, graph) -> list[Measure]:
    """Attach Record Count + per-entity Distinct Counts to the primary fact, in place."""
    from grain_intelligence import analyze_grain  # lazy: avoid a package import cycle

    profile = analyze_grain(model)
    fact = model.entity(profile.primary_fact) if profile.primary_fact else None
    if fact is None:
        return []

    existing = {m.name.lower() for e in model.entities for m in e.measures}
    created: list[Measure] = []

    def _add(m: Measure) -> None:
        if m.name.lower() in existing:
            return
        existing.add(m.name.lower())
        fact.measures.append(m)        # attach to the fact so it leads the analysis
        created.append(m)

    # Record Count — COUNT over the fact grain (count a PK column, non-null ⇒ row count).
    pk_col = fact.primary_key[0] if fact.primary_key else _any_column(fact)
    if pk_col:
        _add(Measure(
            name="Record Count",
            ref=FieldRef(entity=fact.name, table=fact.table, column=pk_col),
            aggregation="COUNT", metric_type=MetricType.ADDITIVE, format_hint="number",
            is_calculated=True, description=f"Count of {profile.grain_label or fact.name} records"))

    # Distinct Entity Counts — one per declared-FK parent reachable from the fact.
    reachable = _declared_reachable(graph, fact.table)
    seen_parents: set[str] = set()
    for r in graph.relationships:
        if (not r.is_active or r.basis is not RelationshipBasis.DECLARED_FK
                or r.cardinality not in _SAFE):
            continue
        if r.from_table not in reachable or r.to_table in seen_parents:
            continue
        parent = model.entity(r.to_table)
        if parent is None:
            continue
        seen_parents.add(r.to_table)
        if parent.row_count is not None and parent.row_count < _MIN_COUNTABLE_ROWS:
            continue                   # tiny lookup → its count can't grow meaningfully
        _add(Measure(
            name=f"{parent.name} Count",
            ref=FieldRef(entity=r.from_table, table=r.from_table, column=r.from_column),
            aggregation="COUNT_DISTINCT", metric_type=MetricType.SEMI_ADDITIVE,
            format_hint="number", is_calculated=True,
            description=f"Distinct {parent.name} count"))

    return created


# ── helpers ───────────────────────────────────────────────────────────────────────

def _declared_reachable(graph, base_table: str) -> set[str]:
    """The fact + its ancestors via declared-FK N:1 edges (where FK columns can be counted)."""
    edges = [r for r in graph.relationships
             if r.is_active and r.basis is RelationshipBasis.DECLARED_FK and r.cardinality in _SAFE]
    reachable = {base_table}
    changed = True
    while changed:
        changed = False
        for r in edges:
            if r.from_table in reachable and r.to_table not in reachable:
                reachable.add(r.to_table)
                changed = True
    return reachable


def _any_column(entity) -> str | None:
    if entity.measures and entity.measures[0].ref:
        return entity.measures[0].ref.column
    if entity.dimensions and entity.dimensions[0].ref:
        return entity.dimensions[0].ref.column
    return None
