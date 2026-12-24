"""
Connector + schema-discovery tests (Phase 20, slices 1–2).

All deterministic, no external services: a temp-file SQLite star schema exercises
the SQL connector + declared-FK relationships; a temp CSV exercises the file
connector. Discovery is asserted on both.
"""
from __future__ import annotations

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from data_connectors import (
    ConnectionConfig,
    NormalizedType,
    SourceKind,
    get_connector,
    supported_kinds,
)
from data_connectors.type_normalizer import normalize_pandas_dtype, normalize_sql_type
from schema_discovery import discover_source, discover_table
from schema_discovery.models import NumericSemantic, SemanticRole


# ── fixtures ────────────────────────────────────────────────────────────────────

@pytest.fixture()
def sqlite_star(tmp_path):
    """A tiny star schema: customers + products (dims), orders (fact w/ FKs)."""
    db = tmp_path / "star.db"
    engine = create_engine(f"sqlite:///{db}")
    with engine.begin() as c:
        c.execute(text("""
            CREATE TABLE customers (
                customer_id INTEGER PRIMARY KEY,
                customer_name TEXT,
                region TEXT,
                segment TEXT
            )"""))
        c.execute(text("""
            CREATE TABLE products (
                product_id INTEGER PRIMARY KEY,
                product_name TEXT,
                category TEXT
            )"""))
        c.execute(text("""
            CREATE TABLE orders (
                order_id INTEGER PRIMARY KEY,
                order_date DATE,
                customer_id INTEGER REFERENCES customers(customer_id),
                product_id INTEGER REFERENCES products(product_id),
                revenue REAL,
                quantity INTEGER,
                discount_rate REAL
            )"""))
        for i in range(1, 6):
            c.execute(text("INSERT INTO customers VALUES (:i,:n,:r,:s)"),
                      {"i": i, "n": f"Cust {i}", "r": ["North", "South"][i % 2], "s": "SMB"})
            c.execute(text("INSERT INTO products VALUES (:i,:n,:c)"),
                      {"i": i, "n": f"Prod {i}", "c": "Hardware"})
        for i in range(1, 21):
            c.execute(text(
                "INSERT INTO orders VALUES (:o,:d,:c,:p,:rev,:q,:dr)"),
                {"o": i, "d": f"2024-01-{(i % 28) + 1:02d}", "c": (i % 5) + 1,
                 "p": (i % 5) + 1, "rev": 100.0 * i, "q": i, "dr": 0.1})
    engine.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="star")


@pytest.fixture()
def csv_source(tmp_path):
    df = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=12, freq="MS"),
        "region": ["North", "South"] * 6,
        "revenue": [100.0 + i for i in range(12)],
        "margin_pct": [0.2] * 12,
        "order_id": range(1000, 1012),
        "customer_name": [f"Customer {i}" for i in range(12)],
    })
    path = tmp_path / "sales.csv"
    df.to_csv(path, index=False)
    return ConnectionConfig(kind=SourceKind.CSV, file_path=str(path))


# ── type normalizer ──────────────────────────────────────────────────────────────

def test_normalize_sql_types():
    assert normalize_sql_type("VARCHAR(255)") is NormalizedType.STRING
    assert normalize_sql_type("BIGINT") is NormalizedType.INTEGER
    assert normalize_sql_type("NUMBER(38,2)") is NormalizedType.FLOAT
    assert normalize_sql_type("TIMESTAMP WITH TIME ZONE") is NormalizedType.DATETIME
    assert normalize_sql_type("DATE") is NormalizedType.DATE
    assert normalize_sql_type("BOOLEAN") is NormalizedType.BOOLEAN
    assert normalize_sql_type("JSONB") is NormalizedType.JSON
    assert normalize_sql_type("") is NormalizedType.UNKNOWN


def test_normalize_pandas_dtypes():
    assert normalize_pandas_dtype(pd.Series([1, 2, 3])) is NormalizedType.INTEGER
    assert normalize_pandas_dtype(pd.Series([1.0, 2.5])) is NormalizedType.FLOAT
    assert normalize_pandas_dtype(pd.Series([True, False])) is NormalizedType.BOOLEAN
    assert normalize_pandas_dtype(pd.Series(["a", "b"])) is NormalizedType.STRING
    assert normalize_pandas_dtype(pd.Series(["2024-01-01", "2024-02-01"])) is NormalizedType.DATETIME


def test_non_iso_date_formats_detected_as_datetime():
    # real-world CSV date layouts must be recognised, else the only time dimension is dropped
    # (no YoY, no forecast). US M/D/YYYY (Superstore), EU D-M-YYYY.
    us = pd.Series(["11/8/2016", "6/12/2017", "10/11/2015", "1/3/2018"] * 7)
    eu = pd.Series(["08-11-2016", "12-06-2017", "11-10-2015"] * 9)
    assert normalize_pandas_dtype(us) is NormalizedType.DATETIME
    assert normalize_pandas_dtype(eu) is NormalizedType.DATETIME
    # …but bare numbers that merely contain a slash must NOT be mistaken for dates
    assert normalize_pandas_dtype(pd.Series(["42420", "90210", "10001"] * 9)) is NormalizedType.STRING
    assert normalize_pandas_dtype(pd.Series(["1/2", "3/4", "5/6"] * 9)) is NormalizedType.STRING


# ── registry ─────────────────────────────────────────────────────────────────────

def test_registry_covers_all_kinds():
    kinds = set(supported_kinds())
    for k in SourceKind:
        assert k in kinds, f"{k} not registered"


# ── SQL connector introspection ──────────────────────────────────────────────────

def test_sqlite_introspection(sqlite_star):
    with get_connector(sqlite_star) as conn:
        assert conn.test_connection() is True
        src = conn.introspect()

    assert {t.name for t in src.tables} == {"customers", "products", "orders"}
    orders = src.table("orders")
    assert orders.row_count == 20
    assert orders.primary_keys == ["order_id"]

    # Declared FKs surfaced as relationship candidates.
    bases = {(r.from_table, r.from_column, r.to_table) for r in src.relationship_candidates}
    assert ("orders", "customer_id", "customers") in bases
    assert ("orders", "product_id", "products") in bases
    assert all(r.basis == "declared_fk" and r.confidence == 1.0
               for r in src.relationship_candidates)

    rev = next(c for c in orders.columns if c.name == "revenue")
    assert rev.normalized_type is NormalizedType.FLOAT
    odate = next(c for c in orders.columns if c.name == "order_date")
    assert odate.normalized_type is NormalizedType.DATE


def test_introspection_survives_dirty_real_world_export(tmp_path):
    """A real Kaggle-style export (F1) ships two defects that used to CRASH introspection:
    a blank-named all-NULL junk column (CSV import artifact), and a sentinel '' / stray
    text value inside a numeric-declared column (which tripped SQLAlchemy's DECIMAL value
    processor → TypeError, not a SQLAlchemyError, so it escaped the sampler). The connector
    must now degrade gracefully and still describe every table."""
    db = tmp_path / "dirty.db"
    engine = create_engine(f"sqlite:///{db}")
    with engine.begin() as c:
        # `score REAL` will hold '' and a stray time string; trailing "" is a blank-named col.
        c.execute(text('CREATE TABLE events (id INTEGER PRIMARY KEY, label TEXT, score REAL, "" TEXT)'))
        c.execute(text('INSERT INTO events VALUES (1, "a", 12.5, NULL)'))
        c.execute(text('INSERT INTO events VALUES (2, "b", \'\', NULL)'))        # '' sentinel in numeric col
        c.execute(text('INSERT INTO events VALUES (3, "c", \'01:42.6\', NULL)'))  # stray text in numeric col
    engine.dispose()
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="dirty")

    with get_connector(cfg) as conn:
        assert conn.test_connection() is True
        src = conn.introspect()  # must NOT raise

    events = src.table("events")
    assert events.row_count == 3
    # the good columns still sampled despite the dirty numeric cells …
    label = next(c for c in events.columns if c.name == "label")
    assert label.sample_values  # non-empty
    # … and the blank-named junk column is described but carries no sample values.
    blank = next((c for c in events.columns if c.name == ""), None)
    assert blank is not None and blank.sample_values == []


# ── discovery over SQL ────────────────────────────────────────────────────────────

def test_discovery_classifies_star_schema(sqlite_star):
    with get_connector(sqlite_star) as conn:
        src = conn.introspect()
    profiles = {p.table: p for p in discover_source(src)}

    orders = profiles["orders"]
    assert orders.table_role == "fact"
    assert orders.time_field == "order_date"
    assert "revenue" in orders.measures
    assert orders.field("order_id").role is SemanticRole.IDENTIFIER
    assert orders.field("order_id").is_primary_key
    assert orders.field("customer_id").is_foreign_key
    # discount_rate must read as a ratio (AVG), never additive.
    assert orders.field("discount_rate").numeric_semantic is NumericSemantic.RATIO
    assert orders.field("revenue").numeric_semantic is NumericSemantic.ADDITIVE

    customers = profiles["customers"]
    assert customers.table_role == "dimension"
    assert customers.entity_hint == "Customer"
    assert "region" in customers.dimensions


# ── file connector + discovery ────────────────────────────────────────────────────

def test_csv_connector_and_discovery(csv_source):
    with get_connector(csv_source) as conn:
        assert conn.test_connection()
        src = conn.introspect()
    assert len(src.tables) == 1
    table = src.tables[0]
    assert table.name == "sales"
    assert table.row_count == 12

    profile = discover_table(table)
    assert profile.time_field == "date"
    assert "revenue" in profile.measures
    assert profile.field("revenue").numeric_semantic is NumericSemantic.ADDITIVE
    assert profile.field("margin_pct").numeric_semantic is NumericSemantic.RATIO
    assert profile.field("order_id").role is SemanticRole.IDENTIFIER
    assert profile.field("customer_name").role is SemanticRole.DESCRIPTIVE


def test_missing_file_fails_cleanly():
    cfg = ConnectionConfig(kind=SourceKind.CSV, file_path="/nonexistent/x.csv")
    conn = get_connector(cfg)
    assert conn.test_connection() is False
