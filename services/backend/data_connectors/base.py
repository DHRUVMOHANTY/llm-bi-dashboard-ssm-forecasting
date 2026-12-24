"""
The connector contract. Every backend — relational warehouse or flat file —
implements :class:`Connector`, exposing a uniform, *structure-only* introspection
surface. Higher layers depend solely on this ABC, never on a concrete driver.

The contract is intentionally narrow:
  * ``test_connection`` — cheap reachability/credential check.
  * ``list_tables``     — enumerate available tables/views.
  * ``describe_table``  — full normalized descriptor for one table + a small sample.
  * ``introspect``      — describe the whole source (tables + declared relationships).

Connectors must NOT run aggregations or full scans. Analytical querying happens
later, behind the safe query planner. This keeps introspection fast and bounded.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from .models import (
    ConnectionConfig,
    RelationshipCandidate,
    SourceDescriptor,
    TableDescriptor,
)


class Connector(ABC):
    """Abstract base for all data-source connectors."""

    #: Default number of rows sampled per table for stats + previews.
    default_sample_size: int = 50

    def __init__(self, config: ConnectionConfig):
        self.config = config

    # ── lifecycle ──────────────────────────────────────────────────────────────

    @abstractmethod
    def test_connection(self) -> bool:
        """Return True if the source is reachable and credentials are valid."""

    def close(self) -> None:
        """Release any held resources (engines, file handles). Safe to call twice."""

    def __enter__(self) -> "Connector":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # ── introspection ───────────────────────────────────────────────────────────

    @abstractmethod
    def list_tables(self) -> list[str]:
        """Qualified table/view names available on this source."""

    @abstractmethod
    def describe_table(self, name: str, sample_size: int | None = None) -> TableDescriptor:
        """Full normalized descriptor for one table, including a bounded row sample."""

    def run_query(self, statement) -> list[dict]:
        """
        Execute a *planner-compiled* SQLAlchemy statement and return rows as dicts.
        Only the safe query planner produces these statements; connectors never accept
        raw SQL strings. File-backed connectors leave this to the runtime query engine.
        """
        raise NotImplementedError(f"{type(self).__name__} does not support query execution")

    def dialect_name(self) -> str:
        """SQL dialect identifier for the compiler (e.g. 'postgresql', 'sqlite')."""
        return "sqlite"

    def declared_relationships(self) -> list[RelationshipCandidate]:
        """
        Relationship candidates the *source itself* declares (foreign keys).
        Default derives them from each table's ``foreign_keys``; SQL connectors
        may override for efficiency. Inferred relationships are added later by
        the relationship_engine, not here.
        """
        cands: list[RelationshipCandidate] = []
        for table in self._describe_all():
            for fk in table.foreign_keys:
                cands.append(RelationshipCandidate(
                    from_table=table.name,
                    from_column=fk.column,
                    to_table=fk.ref_table,
                    to_column=fk.ref_column,
                    basis="declared_fk",
                    confidence=1.0,
                ))
        return cands

    def introspect(
        self,
        sample_size: int | None = None,
        include_relationships: bool = True,
    ) -> SourceDescriptor:
        """Describe the entire source: every table + declared relationships."""
        tables = [
            self.describe_table(name, sample_size=sample_size)
            for name in self.list_tables()
        ]
        rels: list[RelationshipCandidate] = []
        if include_relationships:
            rels = [
                RelationshipCandidate(
                    from_table=t.name, from_column=fk.column,
                    to_table=fk.ref_table, to_column=fk.ref_column,
                    basis="declared_fk", confidence=1.0,
                )
                for t in tables for fk in t.foreign_keys
            ]
        return SourceDescriptor(
            source_id=self._source_id(),
            kind=self.config.kind,
            display_name=self.config.display_name or self._default_display_name(),
            tables=tables,
            relationship_candidates=rels,
        )

    # ── helpers concrete connectors may rely on / override ───────────────────────

    def _describe_all(self) -> list[TableDescriptor]:
        return [self.describe_table(n) for n in self.list_tables()]

    def _source_id(self) -> str:
        return f"{self.config.kind.value}:{self._default_display_name()}"

    def _default_display_name(self) -> str:
        return (
            self.config.display_name
            or self.config.database
            or self.config.file_path
            or self.config.kind.value
        )
