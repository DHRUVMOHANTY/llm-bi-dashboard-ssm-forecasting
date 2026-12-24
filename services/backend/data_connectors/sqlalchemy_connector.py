"""
One connector for every relational / warehouse source reachable through a
SQLAlchemy dialect: PostgreSQL, MySQL, SQLite, Redshift, Snowflake, BigQuery.

Structure is read through SQLAlchemy's :class:`Inspector` (no dialect-specific
SQL), and a bounded sample is pulled with a single ``SELECT … LIMIT n``. Row
counts use the planner-friendly ``COUNT(*)`` only for small/declared sources and
are left ``None`` when a cheap estimate is unavailable — we never block
introspection on a full scan of a billion-row fact table.
"""

from __future__ import annotations

import logging
from urllib.parse import quote_plus

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from .base import Connector
from .errors import ConnectionFailedError, IntrospectionError
from .models import (
    ColumnDescriptor,
    ConnectionConfig,
    ForeignKeyRef,
    NormalizedType,
    SourceKind,
    TableDescriptor,
)
from .type_normalizer import normalize_sql_type

logger = logging.getLogger(__name__)

# Per-kind SQLAlchemy URL driver prefix. Warehouse drivers (snowflake-sqlalchemy,
# sqlalchemy-bigquery, sqlalchemy-redshift) are optional installs; the prefix is
# declared here so wiring them up later needs no code change beyond `pip install`.
_DRIVER_PREFIX: dict[SourceKind, str] = {
    SourceKind.POSTGRESQL: "postgresql+psycopg2",
    SourceKind.MYSQL: "mysql+pymysql",
    SourceKind.SQLITE: "sqlite",
    SourceKind.REDSHIFT: "redshift+psycopg2",
    SourceKind.SNOWFLAKE: "snowflake",
    SourceKind.BIGQUERY: "bigquery",
}


class SQLAlchemyConnector(Connector):
    """Dialect-agnostic relational connector."""

    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self._engine: Engine | None = None

    # ── engine management ────────────────────────────────────────────────────────

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            try:
                self._engine = create_engine(self._build_url(), pool_pre_ping=True)
            except SQLAlchemyError as exc:  # pragma: no cover - construction errors are rare
                raise ConnectionFailedError(f"Could not build engine: {exc}") from exc
        return self._engine

    def _build_url(self) -> str:
        if self.config.dsn:
            return self.config.dsn
        prefix = _DRIVER_PREFIX.get(self.config.kind)
        if prefix is None:
            raise ConnectionFailedError(f"No SQLAlchemy driver mapping for {self.config.kind}")
        if self.config.kind is SourceKind.SQLITE:
            # database holds the file path; empty → in-memory.
            return f"sqlite:///{self.config.database or ':memory:'}"
        auth = ""
        if self.config.username:
            # URL-encode credentials: passwords routinely contain @ : / ? # which are URL-reserved
            # and otherwise corrupt the DSN (e.g. "Bloodwork@2005" makes the host parse as
            # "2005@host"). quote_plus is safe for the userinfo component.
            auth = quote_plus(self.config.username)
            if self.config.password:
                auth += f":{quote_plus(self.config.password)}"
            auth += "@"
        host = self.config.host or "localhost"
        port = f":{self.config.port}" if self.config.port else ""
        db = f"/{self.config.database}" if self.config.database else ""
        return f"{prefix}://{auth}{host}{port}{db}"

    def close(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None

    # ── lifecycle ─────────────────────────────────────────────────────────────────

    def test_connection(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError as exc:
            raise ConnectionFailedError(str(exc)) from exc

    def dialect_name(self) -> str:
        return self.engine.dialect.name

    def _default_display_name(self) -> str:
        # SQLite "database" is a filesystem path; present the stem, not the full path.
        if self.config.kind is SourceKind.SQLITE and self.config.database:
            from pathlib import Path
            stem = Path(self.config.database).stem
            if stem:
                return stem
        return super()._default_display_name()

    def run_query(self, statement) -> list[dict]:
        """Execute a planner-compiled SQLAlchemy Select; parameters stay bound (safe)."""
        try:
            with self.engine.connect() as conn:
                return [dict(r) for r in conn.execute(statement).mappings().all()]
        except SQLAlchemyError as exc:
            raise IntrospectionError(f"Query execution failed: {exc}") from exc

    # ── introspection ─────────────────────────────────────────────────────────────

    def list_tables(self) -> list[str]:
        try:
            insp = inspect(self.engine)
            schemas = self.config.include_schemas or [None]
            names: list[str] = []
            for schema in schemas:
                for tbl in insp.get_table_names(schema=schema):
                    names.append(f"{schema}.{tbl}" if schema else tbl)
                for view in insp.get_view_names(schema=schema):
                    names.append(f"{schema}.{view}" if schema else view)
            return names
        except SQLAlchemyError as exc:
            raise IntrospectionError(f"Could not list tables: {exc}") from exc

    def describe_table(self, name: str, sample_size: int | None = None) -> TableDescriptor:
        sample_size = sample_size or self.default_sample_size
        schema, table = self._split(name)
        try:
            insp = inspect(self.engine)
            raw_cols = insp.get_columns(table, schema=schema)
            pk = insp.get_pk_constraint(table, schema=schema).get("constrained_columns") or []
            fks = self._read_fks(insp, table, schema)
            views = set(insp.get_view_names(schema=schema))
        except SQLAlchemyError as exc:
            raise IntrospectionError(f"Could not describe {name!r}: {exc}") from exc

        sample_rows = self._sample(schema, table, [c["name"] for c in raw_cols], sample_size)
        columns = [
            self._column(raw, pk, sample_rows)
            for raw in raw_cols
        ]
        return TableDescriptor(
            name=table,
            schema_name=schema,
            kind="view" if table in views else "table",
            row_count=self._row_count(schema, table),
            columns=columns,
            primary_keys=list(pk),
            foreign_keys=fks,
            sample_rows=sample_rows,
        )

    # ── internals ─────────────────────────────────────────────────────────────────

    def _column(self, raw: dict, pk: list[str], sample_rows: list[dict]) -> ColumnDescriptor:
        col_name = raw["name"]
        raw_type = str(raw.get("type", ""))
        vals = [r[col_name] for r in sample_rows if col_name in r]
        non_null = [v for v in vals if v is not None]
        null_fraction = (1.0 - len(non_null) / len(vals)) if vals else None
        return ColumnDescriptor(
            name=col_name,
            raw_type=raw_type,
            normalized_type=normalize_sql_type(raw_type),
            nullable=bool(raw.get("nullable", True)),
            primary_key=col_name in pk,
            sample_values=non_null[:10],
            null_fraction=round(null_fraction, 4) if null_fraction is not None else None,
            distinct_in_sample=len({_hashable(v) for v in non_null}) if non_null else 0,
        )

    def _read_fks(self, insp, table: str, schema: str | None) -> list[ForeignKeyRef]:
        out: list[ForeignKeyRef] = []
        for fk in insp.get_foreign_keys(table, schema=schema):
            cols = fk.get("constrained_columns") or []
            ref_cols = fk.get("referred_columns") or []
            ref_table = fk.get("referred_table")
            for local, remote in zip(cols, ref_cols):
                if ref_table:
                    out.append(ForeignKeyRef(
                        column=local,
                        ref_table=ref_table,
                        ref_column=remote,
                        ref_schema=fk.get("referred_schema"),
                    ))
        return out

    def _sample(self, schema, table, cols, n) -> list[dict]:
        # Read a bounded sample with raw, type-agnostic SQL — never by reflecting the
        # table and SELECTing through typed columns. Reflection + typed columns make
        # SQLAlchemy attach a DECIMAL/INTEGER value processor to every cell, which
        # raises (e.g. ``TypeError: must be real number, not str``) the moment a
        # real-world export stores a sentinel ('' / '\\N') or a stray string in a
        # numeric column — killing introspection of the whole source. A text() query
        # returns the driver's native values untouched, so a dirty cell degrades to a
        # harmless string instead of a hard failure. It also sidesteps reflection of
        # blank-named junk columns (a common CSV→SQLite import artifact).
        prep = self.engine.dialect.identifier_preparer
        select_cols = [c for c in cols if c and c.strip()]
        if not select_cols:
            return []
        col_sql = ", ".join(prep.quote(c) for c in select_cols)
        ident = prep.quote(table) if schema is None else f"{prep.quote(schema)}.{prep.quote(table)}"
        try:
            limit = int(n)  # our own value → safe to inline; some dialects reject a bound LIMIT
            with self.engine.connect() as conn:
                rows = conn.execute(text(f"SELECT {col_sql} FROM {ident} LIMIT {limit}")).mappings().all()
            return [dict(r) for r in rows]
        except Exception as exc:  # noqa: BLE001 - any driver/processor error → empty sample, never block
            logger.warning("Sampling %s failed (%s); returning empty sample", table, exc)
            return []

    def _row_count(self, schema, table) -> int | None:
        # Cheap exact count for SQLite/small sources; skip for warehouses where a
        # COUNT(*) can be a full scan. Heuristic: only count SQLite eagerly.
        if self.config.kind is not SourceKind.SQLITE:
            return None
        try:
            ident = f'"{table}"' if schema is None else f'"{schema}"."{table}"'
            with self.engine.connect() as conn:
                return int(conn.execute(text(f"SELECT COUNT(*) FROM {ident}")).scalar_one())
        except SQLAlchemyError:
            return None

    @staticmethod
    def _split(name: str) -> tuple[str | None, str]:
        if "." in name:
            schema, table = name.split(".", 1)
            return schema, table
        return None, name


def _hashable(v):
    """Make sample values hashable for distinct counting (lists/dicts → repr)."""
    try:
        hash(v)
        return v
    except TypeError:
        return repr(v)
