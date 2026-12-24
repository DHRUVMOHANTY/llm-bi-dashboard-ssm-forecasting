"""
Typed contracts for the relationship engine (Phase 20, slice 3).

A :class:`Relationship` is a *validated, directional* join between two tables with
a classified cardinality — the same primitive Power BI's relationship view and
LookML's ``join`` blocks are built from. The :class:`RelationshipGraph` turns the
flat list into something queryable: adjacency, shortest join paths, and trap
detection that the query planner needs to build correct multi-table SQL.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Cardinality(str, Enum):
    """Join cardinality, read from the *many* → *one* (child → parent) direction."""
    ONE_TO_ONE = "1:1"
    MANY_TO_ONE = "N:1"      # fact → dimension (the common, safe case)
    ONE_TO_MANY = "1:N"
    MANY_TO_MANY = "N:N"     # needs a bridge; aggregations can fan out
    UNKNOWN = "?"


class RelationshipBasis(str, Enum):
    DECLARED_FK = "declared_fk"     # authoritative; the source declared it
    NAME_MATCH = "name_match"       # inferred: column/table naming convention
    VALUE_OVERLAP = "value_overlap" # inferred: sample values of A ⊆ keys of B


class Relationship(BaseModel):
    """One directional join: ``from_table.from_column`` → ``to_table.to_column``."""
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    cardinality: Cardinality
    basis: RelationshipBasis
    confidence: float = Field(ge=0.0, le=1.0)
    # When several relationships connect the same pair of tables, exactly one is
    # "active" (Power BI semantics) — the planner joins on the active one by default.
    is_active: bool = True
    reason: str = ""

    @property
    def key(self) -> tuple[str, str, str, str]:
        return (self.from_table, self.from_column, self.to_table, self.to_column)


class JoinStep(BaseModel):
    """One hop in a join path."""
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    cardinality: Cardinality


class Hierarchy(BaseModel):
    """A parent→child chain of tables (snowflaked dimensions, or self-reference)."""
    name: str
    levels: list[str]                # ordered table names, coarsest → finest
    basis: str                       # "self_reference" | "snowflake"


class RelationshipGraph(BaseModel):
    """The full join graph for a source."""
    relationships: list[Relationship] = Field(default_factory=list)
    hierarchies: list[Hierarchy] = Field(default_factory=list)
    # Tables that are the "many" side of multiple facts → fan-trap risk for the planner.
    fan_trap_tables: list[str] = Field(default_factory=list)
    graph_version: str = "1.0"

    # ── queries the planner relies on (computed, not persisted) ──────────────────

    def neighbors(self, table: str) -> list[Relationship]:
        """Active relationships touching ``table`` (either direction)."""
        return [
            r for r in self.relationships
            if r.is_active and (r.from_table == table or r.to_table == table)
        ]

    def join_path(self, start: str, end: str) -> list[JoinStep] | None:
        """
        Shortest active join path between two tables (BFS over the undirected graph),
        oriented so each step reads child→parent where possible. Returns None if the
        tables are not connected. This is what lets a query span fact↔dimension↔dimension.
        """
        if start == end:
            return []
        # adjacency: table → list of (neighbor, relationship)
        adj: dict[str, list[tuple[str, Relationship]]] = {}
        for r in self.relationships:
            if not r.is_active:
                continue
            adj.setdefault(r.from_table, []).append((r.to_table, r))
            adj.setdefault(r.to_table, []).append((r.from_table, r))

        # BFS with deterministic ordering (sorted neighbors) for reproducibility.
        from collections import deque
        prev: dict[str, tuple[str, Relationship]] = {}
        seen = {start}
        q = deque([start])
        while q:
            cur = q.popleft()
            for nxt, rel in sorted(adj.get(cur, []), key=lambda x: x[0]):
                if nxt in seen:
                    continue
                seen.add(nxt)
                prev[nxt] = (cur, rel)
                if nxt == end:
                    return self._reconstruct(start, end, prev)
                q.append(nxt)
        return None

    def _reconstruct(self, start, end, prev) -> list[JoinStep]:
        chain: list[tuple[str, Relationship]] = []
        node = end
        while node != start:
            parent, rel = prev[node]
            chain.append((node, rel))
            node = parent
        chain.reverse()
        steps: list[JoinStep] = []
        for _node, rel in chain:
            steps.append(JoinStep(
                from_table=rel.from_table, from_column=rel.from_column,
                to_table=rel.to_table, to_column=rel.to_column,
                cardinality=rel.cardinality,
            ))
        return steps
