"""
Typed contracts for the data connector layer (Phase 20, slice 1).

These descriptors are the *single normalized shape* every data source — a
warehouse table, a Postgres view, an uploaded CSV — is flattened into before
any higher layer (schema discovery, relationship detection, semantic modeling)
ever touches it. Nothing above this layer is allowed to know whether the bytes
came from Snowflake or a spreadsheet; it only sees these models.

Design rule: connectors describe *structure and small samples*, never full
data scans. Heavy aggregation belongs to the runtime query engine, behind the
safe query planner — not here.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── Source taxonomy ────────────────────────────────────────────────────────────

class SourceKind(str, Enum):
    """Every supported data source. New backends register against one of these."""
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLITE = "sqlite"
    SNOWFLAKE = "snowflake"
    BIGQUERY = "bigquery"
    REDSHIFT = "redshift"
    CSV = "csv"
    EXCEL = "excel"


# Warehouse/relational sources reachable through a SQLAlchemy dialect URL.
SQL_SOURCE_KINDS: frozenset[SourceKind] = frozenset({
    SourceKind.POSTGRESQL,
    SourceKind.MYSQL,
    SourceKind.SQLITE,
    SourceKind.SNOWFLAKE,
    SourceKind.BIGQUERY,
    SourceKind.REDSHIFT,
})

# File-backed sources flattened to a single logical table.
FILE_SOURCE_KINDS: frozenset[SourceKind] = frozenset({
    SourceKind.CSV,
    SourceKind.EXCEL,
})


class NormalizedType(str, Enum):
    """
    Source-agnostic column type. Every dialect's native type (``VARCHAR``,
    ``NUMBER(38,0)``, pandas ``float64`` …) is collapsed to one of these so the
    discovery engine reasons over a stable vocabulary.
    """
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    STRING = "string"
    DATE = "date"
    DATETIME = "datetime"
    TIME = "time"
    JSON = "json"
    BINARY = "binary"
    UNKNOWN = "unknown"


NUMERIC_TYPES: frozenset[NormalizedType] = frozenset({
    NormalizedType.INTEGER, NormalizedType.FLOAT,
})
TEMPORAL_TYPES: frozenset[NormalizedType] = frozenset({
    NormalizedType.DATE, NormalizedType.DATETIME, NormalizedType.TIME,
})


# ── Connection configuration ───────────────────────────────────────────────────

class ConnectionConfig(BaseModel):
    """
    Everything needed to instantiate a connector. Secrets live here transiently;
    persistence/governance of credentials is a later governance slice — for now
    a config is constructed per request and never written to disk.
    """
    kind: SourceKind
    display_name: str | None = None

    # SQL sources: either a full SQLAlchemy URL, or discrete parts.
    dsn: str | None = None
    host: str | None = None
    port: int | None = None
    database: str | None = None
    username: str | None = None
    password: str | None = None
    # Dialect-specific extras (snowflake account/warehouse, bigquery project …).
    options: dict[str, Any] = Field(default_factory=dict)

    # File sources: an absolute path the backend can read.
    file_path: str | None = None

    # Optional restriction: only introspect these db schemas (Postgres/Snowflake).
    include_schemas: list[str] | None = None


# ── Structural descriptors ─────────────────────────────────────────────────────

class ForeignKeyRef(BaseModel):
    """A foreign key *declared by the source* (authoritative, not inferred)."""
    column: str
    ref_table: str
    ref_column: str
    ref_schema: str | None = None


class ColumnDescriptor(BaseModel):
    name: str
    raw_type: str                       # the source's own type string, for debugging
    normalized_type: NormalizedType
    nullable: bool = True
    primary_key: bool = False
    # Sample-derived stats (cheap; computed from the sample rows only).
    sample_values: list[Any] = Field(default_factory=list)
    null_fraction: float | None = None  # within the sample
    distinct_in_sample: int | None = None


class TableDescriptor(BaseModel):
    """One physical table/view, normalized. The unit schema discovery consumes."""
    name: str
    schema_name: str | None = None      # db schema (Postgres "public", etc.); None for files
    kind: str = "table"                 # "table" | "view"
    row_count: int | None = None        # None when too expensive to count cheaply
    columns: list[ColumnDescriptor] = Field(default_factory=list)
    primary_keys: list[str] = Field(default_factory=list)
    foreign_keys: list[ForeignKeyRef] = Field(default_factory=list)
    sample_rows: list[dict[str, Any]] = Field(default_factory=list)

    @property
    def qualified_name(self) -> str:
        return f"{self.schema_name}.{self.name}" if self.schema_name else self.name


class RelationshipCandidate(BaseModel):
    """
    A possible join between two tables. The connector emits *declared* FKs
    (basis="declared_fk", confidence 1.0); the relationship_engine (next slice)
    adds inferred ones (basis="name_match"/"value_overlap").
    """
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    basis: str                          # "declared_fk" | "name_match" | "value_overlap"
    confidence: float = Field(ge=0.0, le=1.0)


class SourceDescriptor(BaseModel):
    """The full introspection result for one connected source."""
    source_id: str
    kind: SourceKind
    display_name: str
    tables: list[TableDescriptor] = Field(default_factory=list)
    relationship_candidates: list[RelationshipCandidate] = Field(default_factory=list)
    introspect_version: str = "1.0"

    def table(self, name: str) -> TableDescriptor | None:
        for t in self.tables:
            if t.name == name or t.qualified_name == name:
                return t
        return None
