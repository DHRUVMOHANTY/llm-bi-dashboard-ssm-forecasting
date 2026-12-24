"""
Relationship detection — turns a connector's :class:`SourceDescriptor` plus the
discovery profiles into a validated, cardinality-classified join graph.

Three evidence tiers, strongest first (Power BI's auto-detect uses the same idea):
  1. **Declared FK**     — the source told us (confidence 1.0).
  2. **Name match**      — ``orders.customer_id`` → ``customers`` PK by convention.
  3. **Value overlap**   — sampled identifier values of A are contained in B's keys.

Cardinality is read from uniqueness: the parent side is the table whose join
column is a primary key / unique; the child is the other. If both sides are unique
it's 1:1; if neither side is a key it's many-to-many (bridge needed).
"""

from __future__ import annotations

import re

from data_connectors.models import SourceDescriptor, TableDescriptor
from schema_discovery.models import SemanticRole, SemanticTableProfile

from .models import Cardinality, Relationship, RelationshipBasis

# Min share of A's sampled identifier values that must appear in B's keys to call
# a value-overlap relationship. High bar → few false positives.
_OVERLAP_THRESHOLD = 0.6

# Phase 44F — statistical PK inference. A column whose sampled values are essentially all-distinct
# is a key candidate (allow small sampling noise). Used ONLY when a table declared no PK.
_KEY_UNIQUE_RATIO = 0.98


def detect_relationships(
    source: SourceDescriptor,
    profiles: list[SemanticTableProfile],
) -> list[Relationship]:
    """All de-duplicated relationships for a source, ranked declared > name > value."""
    by_name = {t.name: t for t in source.tables}
    prof_by_name = {p.table: p for p in profiles}

    # Phase 44F: effective single primary key per table — declared if present, else statistically
    # inferred (uniqueness + entity-stem name match). Without this, CSV/SQLite loads with no PK
    # constraints (Olist) yield ZERO relationships: both the name-match and value-overlap tiers
    # need a keyed parent. Computed once and shared by every tier + cardinality.
    effective_pk = {t.name: _effective_single_pk(t) for t in source.tables}

    found: dict[tuple, Relationship] = {}

    def offer(rel: Relationship) -> None:
        # Keep the highest-confidence relationship per directed column pair.
        existing = found.get(rel.key)
        if existing is None or rel.confidence > existing.confidence:
            found[rel.key] = rel

    for rel in _declared(source, by_name, effective_pk):
        offer(rel)
    for rel in _name_matched(source, by_name, prof_by_name, effective_pk):
        offer(rel)
    for rel in _value_overlap(source, by_name, prof_by_name, effective_pk):
        offer(rel)

    return _resolve_active(sorted(
        found.values(),
        key=lambda r: (r.from_table, r.to_table, -r.confidence),
    ))


def _effective_single_pk(table: TableDescriptor) -> str | None:
    """The table's single primary/natural key — declared if it has one, else inferred for sources
    that declare none (CSV/SQLite loads). Inference is deliberately conservative: a column qualifies
    only if it is an identifier that is ~unique in sample AND its name stem matches the table's
    entity stem (customers→customer_id). The stem requirement is what stops a fact's FK column
    (orders.customer_id, both ~unique in a small sample) from being mistaken for the table's own
    key, and stops a child fact (order_payments.order_id) from becoming a spurious parent."""
    if len(table.primary_keys) == 1:
        return table.primary_keys[0]
    if table.primary_keys:           # composite PK → no single-column parent key
        return None
    sample_n = len(table.sample_rows or [])
    if sample_n < 5:
        return None
    stems = _table_stems(table.name)
    for c in table.columns:
        if not _ID_SUFFIX.search(c.name):
            continue
        if (c.distinct_in_sample or 0) < _KEY_UNIQUE_RATIO * sample_n:
            continue
        if _strip_id_suffix(c.name) in stems:    # mandatory stem match → low false-positive rate
            return c.name
    return None


# ── tier 1: declared FKs ─────────────────────────────────────────────────────────

def _declared(source: SourceDescriptor, by_name, effective_pk) -> list[Relationship]:
    out: list[Relationship] = []
    for table in source.tables:
        for fk in table.foreign_keys:
            target = by_name.get(fk.ref_table)
            out.append(Relationship(
                from_table=table.name, from_column=fk.column,
                to_table=fk.ref_table, to_column=fk.ref_column,
                cardinality=_cardinality(table, fk.column, target, fk.ref_column, effective_pk),
                basis=RelationshipBasis.DECLARED_FK, confidence=1.0,
                reason=f"declared foreign key {table.name}.{fk.column} → {fk.ref_table}.{fk.ref_column}",
            ))
    return out


# ── tier 2: name-based inference ──────────────────────────────────────────────────

def _name_matched(source: SourceDescriptor, by_name, prof_by_name, effective_pk) -> list[Relationship]:
    out: list[Relationship] = []
    pk_index = _primary_key_index(source, effective_pk)  # entity stem -> (table, pk_col)
    for table in source.tables:
        prof = prof_by_name.get(table.name)
        id_cols = _reference_columns(table, prof, effective_pk)
        for col in id_cols:
            stem = _strip_id_suffix(col)
            if not stem:
                continue
            for cand_table, cand_pk in _lookup_targets(stem, pk_index):
                if cand_table == table.name:
                    continue
                target = by_name[cand_table]
                out.append(Relationship(
                    from_table=table.name, from_column=col,
                    to_table=cand_table, to_column=cand_pk,
                    cardinality=_cardinality(table, col, target, cand_pk, effective_pk),
                    basis=RelationshipBasis.NAME_MATCH, confidence=0.75,
                    reason=f"name convention: {col!r} → {cand_table}.{cand_pk}",
                ))
    return out


# ── tier 3: value-overlap inference ───────────────────────────────────────────────

def _value_overlap(source: SourceDescriptor, by_name, prof_by_name, effective_pk) -> list[Relationship]:
    out: list[Relationship] = []
    # Candidate parents: tables with a single-column key (declared or inferred) + its sampled set.
    parents: list[tuple[str, str, set]] = []
    for t in source.tables:
        pk = effective_pk.get(t.name)
        if pk:
            keys = _sample_set(t, pk)
            if keys:
                parents.append((t.name, pk, keys))

    for table in source.tables:
        prof = prof_by_name.get(table.name)
        for col in _reference_columns(table, prof, effective_pk):
            vals = _sample_set(table, col)
            if not vals:
                continue
            for ptable, pk, keys in parents:
                # Never infer a self-reference from value overlap: a reference column
                # trivially overlaps its own table's PK. Genuine self-references arrive
                # via declared FK or explicit naming (parent_id), handled elsewhere.
                if ptable == table.name:
                    continue
                containment = len(vals & keys) / len(vals)
                if containment >= _OVERLAP_THRESHOLD:
                    target = by_name[ptable]
                    out.append(Relationship(
                        from_table=table.name, from_column=col,
                        to_table=ptable, to_column=pk,
                        cardinality=_cardinality(table, col, target, pk),
                        basis=RelationshipBasis.VALUE_OVERLAP,
                        confidence=round(0.55 + 0.35 * containment, 3),
                        reason=f"{containment:.0%} of sampled {table.name}.{col} values found in {ptable}.{pk}",
                    ))
    return out


# ── cardinality + active resolution ───────────────────────────────────────────────

def _cardinality(child: TableDescriptor, child_col: str,
                 parent: TableDescriptor | None, parent_col: str,
                 effective_pk: dict[str, str | None] | None = None) -> Cardinality:
    # Uniqueness from the EFFECTIVE key (declared or 44F-inferred), so a no-PK source still
    # classifies the healthy fact→dim shape as MANY_TO_ONE instead of MANY_TO_MANY.
    effective_pk = effective_pk or {}
    parent_unique = bool(parent and (parent_col in parent.primary_keys
                                     or effective_pk.get(parent.name) == parent_col))
    child_unique = (child_col in child.primary_keys
                    or effective_pk.get(child.name) == child_col)
    if parent_unique and child_unique:
        return Cardinality.ONE_TO_ONE
    if parent_unique and not child_unique:
        return Cardinality.MANY_TO_ONE     # the healthy fact→dim shape
    if not parent_unique and child_unique:
        return Cardinality.ONE_TO_MANY
    return Cardinality.MANY_TO_MANY


def _resolve_active(rels: list[Relationship]) -> list[Relationship]:
    """
    When multiple relationships connect the same unordered table pair, keep one
    ACTIVE (highest confidence) and mark the rest inactive — Power BI's rule that
    prevents ambiguous join paths. Mutates copies, returns the full list.
    """
    seen_pairs: set[frozenset] = set()
    resolved: list[Relationship] = []
    for r in sorted(rels, key=lambda x: -x.confidence):
        pair = frozenset({r.from_table, r.to_table})
        active = pair not in seen_pairs
        seen_pairs.add(pair)
        resolved.append(r.model_copy(update={"is_active": active}))
    # Restore stable ordering for output.
    return sorted(resolved, key=lambda r: (r.from_table, r.to_table, -r.confidence))


# ── small helpers ──────────────────────────────────────────────────────────────────

_ID_SUFFIX = re.compile(r"(_id|_key|_code|_no|_num|id|key|code)$", re.IGNORECASE)


def _strip_id_suffix(col: str) -> str | None:
    m = _ID_SUFFIX.search(col)
    if not m:
        return None
    stem = col[: m.start()].rstrip("_").lower()
    return stem or None


def _identifier_columns(table: TableDescriptor, prof: SemanticTableProfile | None) -> list[str]:
    if prof is not None:
        return [f.column for f in prof.fields if f.role is SemanticRole.IDENTIFIER]
    return [c.name for c in table.columns if _ID_SUFFIX.search(c.name)]


def _reference_columns(table: TableDescriptor, prof: SemanticTableProfile | None,
                       effective_pk: dict[str, str | None] | None = None) -> list[str]:
    """
    Identifier columns that can *reference another table* (FK candidates). A table's
    own sole primary key is its identity, not a reference, so it is excluded — this
    is what stops small sequential integer PKs ({1,2,3}) from spuriously "overlapping"
    every other table's PK. Composite-PK members are kept (bridge tables join on them).
    The 44F-inferred key is excluded too (a table's own inferred key isn't a reference).
    """
    sole_pk = table.primary_keys[0] if len(table.primary_keys) == 1 else None
    inferred = (effective_pk or {}).get(table.name)
    own_keys = {k for k in (sole_pk, inferred) if k}
    return [c for c in _identifier_columns(table, prof) if c not in own_keys]


def _primary_key_index(source: SourceDescriptor,
                       effective_pk: dict[str, str | None]) -> dict[str, list[tuple[str, str]]]:
    """Map an entity stem (singular & plural) → [(table, key_col)] for fast lookup. Uses the
    effective key (declared or 44F-inferred) so name-match works on no-PK sources."""
    index: dict[str, list[tuple[str, str]]] = {}
    for t in source.tables:
        pk = effective_pk.get(t.name)
        if not pk:
            continue
        for stem in _table_stems(t.name):
            index.setdefault(stem, []).append((t.name, pk))
    return index


def _lookup_targets(stem: str, index) -> list[tuple[str, str]]:
    for key in (stem, _pluralize(stem), _singularize(stem)):
        if key in index:
            return index[key]
    return []


def _table_stems(name: str) -> set[str]:
    base = re.split(r"[._]", name)[-1].replace("dim_", "").replace("fact_", "").lower()
    return {base, _singularize(base), _pluralize(base)}


def _sample_set(table: TableDescriptor, col: str) -> set:
    for c in table.columns:
        if c.name == col:
            return {_hashable(v) for v in c.sample_values if v is not None}
    return set()


def _singularize(w: str) -> str:
    if w.endswith("ies") and len(w) > 3:
        return w[:-3] + "y"
    if w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _pluralize(w: str) -> str:
    if w.endswith("y") and len(w) > 1 and w[-2] not in "aeiou":
        return w[:-1] + "ies"
    if not w.endswith("s"):
        return w + "s"
    return w


def _hashable(v):
    try:
        hash(v)
        return v
    except TypeError:
        return repr(v)
