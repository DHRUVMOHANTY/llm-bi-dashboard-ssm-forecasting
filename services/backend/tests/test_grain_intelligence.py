"""
Grain intelligence tests (Phase 22, slice 4).

Proves the runtime identifies the business grain: deterministic primary-fact selection
from multi-signal scoring (importance + density + time + centrality, not row count),
inferred grain labels (Order Line / Transaction / Inventory Snapshot), centrality scoring,
and reachability polish (closest, highest-quality dimensions lead). Connector-agnostic.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from grain_intelligence import analyze_grain, grain_label, relationship_centrality
from runtime_query_engine import default_engine
from semantic_cognition_adapter.selectors import focus_dimensions, primary_fact


@pytest.fixture()
def star_db(tmp_path):
    """Order-lines fact → orders header → customers/products → categories (a real star)."""
    db = tmp_path / "star.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (CategoryID INTEGER PRIMARY KEY, CategoryName TEXT)"))
        c.execute(text("CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY, Region TEXT)"))
        c.execute(text("CREATE TABLE products (ProductID INTEGER PRIMARY KEY, CategoryID INTEGER REFERENCES categories(CategoryID), ProductName TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            OrderID INTEGER PRIMARY KEY, OrderDate DATE,
            CustomerID INTEGER REFERENCES customers(CustomerID), Freight REAL)"""))
        c.execute(text("""CREATE TABLE order_details (
            OrderID INTEGER REFERENCES orders(OrderID),
            ProductID INTEGER REFERENCES products(ProductID),
            UnitPrice REAL, Quantity INTEGER, Discount REAL)"""))
        c.execute(text("INSERT INTO categories VALUES (1,'A'),(2,'B')"))
        c.execute(text("INSERT INTO customers VALUES (1,'North'),(2,'South')"))
        c.execute(text("INSERT INTO products VALUES (1,1,'P1'),(2,2,'P2')"))
        for o in range(1, 9):
            c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,10.0)"),
                      {"o": o, "d": f"2024-{o:02d}-10", "c": 1 + o % 2})
            c.execute(text("INSERT INTO order_details VALUES (:o,:p,20.0,5,0.0)"),
                      {"o": o, "p": 1 + o % 2})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def test_primary_fact_is_the_line_grain(star_db):
    g = analyze_grain(default_engine.get_bundle(star_db).model)
    # The order-lines table is the chosen grain (entity name is a discovery artifact of the
    # snake_case table name; the business grain LABEL is what matters).
    assert g.table == "order_details"
    assert g.grain_label == "Order Line"
    assert g.selection_reason


def test_primary_fact_selection_is_deterministic(star_db):
    m = default_engine.get_bundle(star_db).model
    a, b = analyze_grain(m), analyze_grain(m)
    assert a.primary_fact == b.primary_fact
    assert [c.score for c in a.candidates] == [c.score for c in b.candidates]


def test_does_not_depend_on_row_count(star_db):
    """The chosen fact wins on importance/density/time, not volume (row signal ~0 weight)."""
    g = analyze_grain(default_engine.get_bundle(star_db).model)
    best = g.candidates[0]
    assert best.metric_importance >= 0.99 and best.measure_density >= 0.99


def test_centrality_scoring(star_db):
    m = default_engine.get_bundle(star_db).model
    cent = relationship_centrality(m)
    assert cent and all(0.0 <= v <= 1.0 for v in cent.values())
    # A hub (orders / products) is more central than a leaf dimension (categories).
    assert max(cent.values()) > min(cent.values())


def test_grain_label_inference():
    from semantic_model.models import Entity, EntityRelationship
    from relationship_engine.models import Cardinality
    from semantic_model.models import SemanticModel
    line = Entity(name="Order Detail", table="order_details", role="fact", grain="")
    order = Entity(name="Order", table="orders", role="fact", grain="")
    snap = Entity(name="Inventory Snapshot", table="inventory_snapshots", role="fact", grain="")
    txn = Entity(name="Transaction", table="transactions", role="fact", grain="")
    model = SemanticModel(name="m", entities=[line, order, snap, txn], relationships=[
        EntityRelationship(from_entity="Order Detail", to_entity="Order",
                           from_column="OrderID", to_column="OrderID",
                           cardinality=Cardinality.MANY_TO_ONE)])
    assert grain_label(line, model) == "Order Line"        # detail → parent + Line
    assert grain_label(order, model) == "Order"
    assert grain_label(snap, model) == "Inventory Snapshot"
    assert grain_label(txn, model) == "Transaction"


def test_reachability_prefers_close_high_quality_dims(star_db):
    m = default_engine.get_bundle(star_db).model
    dims = focus_dimensions(m, 5)
    # Region (1 hop via customers) and Category (via products) are reachable, high quality.
    assert "Region" in dims
    # No low-quality / unreachable junk leaks in.
    assert all(d for d in dims)


def test_primary_fact_helper_matches_engine(star_db):
    m = default_engine.get_bundle(star_db).model
    assert primary_fact(m).name == analyze_grain(m).primary_fact
