"""
Semantic model tests (Phase 20, slice 4) — entities, typed measures, dimensions,
hierarchies, derived metrics, entity relationships. Built from the same SQLite
star schema, asserting the business-entity reading is correct and honest about
aggregation (Margin % must never be additive).
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind, get_connector
from semantic_model import build_model_from_source
from semantic_model.models import MetricType


@pytest.fixture()
def sales_db(tmp_path):
    db = tmp_path / "sales.db"
    engine = create_engine(f"sqlite:///{db}")
    with engine.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, country TEXT, city TEXT, segment TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL,
            cost REAL,
            quantity INTEGER,
            margin_pct REAL
        )"""))
        for i in range(1, 4):
            c.execute(text("INSERT INTO customers VALUES (:i,:n,:co,:ci,:s)"),
                      {"i": i, "n": f"C{i}", "co": "US", "ci": "NYC", "s": "SMB"})
        for i in range(1, 13):
            c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co,:q,:m)"),
                      {"o": i, "d": "2024-01-01", "c": (i % 3) + 1,
                       "r": 100.0 * i, "co": 40.0 * i, "q": i, "m": 0.6})
    engine.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Sales")


@pytest.fixture()
def model(sales_db):
    with get_connector(sales_db) as conn:
        src = conn.introspect()
    return build_model_from_source(src)


def test_entities_named_and_typed(model):
    names = {e.name for e in model.entities}
    assert {"Order", "Customer"} <= names
    order = model.entity("Order")
    assert order.role == "fact"
    assert order.time_dimension is not None
    customer = model.entity("Customer")
    assert customer.role == "dimension"
    assert customer.primary_key == ["customer_id"]


def test_measure_typing_is_honest(model):
    order = model.entity("Order")
    by_name = {m.ref.column: m for m in order.measures if m.ref}
    assert by_name["revenue"].metric_type is MetricType.ADDITIVE
    assert by_name["revenue"].aggregation == "SUM"
    # Margin % must NOT be additive — this is the trust guarantee.
    assert by_name["margin_pct"].metric_type is MetricType.NON_ADDITIVE
    assert by_name["revenue"].format_hint == "currency"
    assert by_name["margin_pct"].format_hint == "percent"


def test_entity_relationship_lifted(model):
    rels = model.relationships
    assert any(r.from_entity == "Order" and r.to_entity == "Customer" for r in rels)


def test_derived_metrics_suggested(model):
    derived = {m.name for m in model.derived_metrics}
    # revenue + cost present → Profit; revenue + Profit → Margin %.
    assert "Profit" in derived
    profit = next(m for m in model.derived_metrics if m.name == "Profit")
    assert profit.metric_type is MetricType.DERIVED
    assert set(profit.depends_on) and profit.expression


def test_time_hierarchy_present(model):
    kinds = {h.kind for h in model.hierarchies}
    assert "time" in kinds
    time_h = next(h for h in model.hierarchies if h.kind == "time")
    assert time_h.levels == ["Year", "Quarter", "Month", "Day"]


def test_all_measures_includes_derived(model):
    all_names = {m.name for m in model.all_measures()}
    assert "Profit" in all_names
    assert model.measure("Profit") is not None
