"""
Count-measure synthesis tests (Phase 22, slice 6.5).

Proves count measures are synthesized name-agnostically from PKs + declared FKs (Record
Count, Order/Customer/Product Count), classified with the COUNT role, and trended by Time
Intelligence so entity growth surfaces — Order growth, Customer growth — with no special
casing. COUNT(DISTINCT) is correct and semi-additive (per-period, never summed).
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from metric_intelligence import build_metric_ranking
from metric_intelligence.models import MetricRole
from runtime_query_engine import default_engine
from query_planner import QuerySpec
from time_intelligence import best_time_signal


@pytest.fixture()
def star_growth_db(tmp_path):
    """Order lines → orders → customers; 2 distinct customers / 4 orders in 2023, then 4 / 8
    in 2024 (so Customer & Order counts double YoY)."""
    db = tmp_path / "cg.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY, Region TEXT)"))
        c.execute(text("CREATE TABLE products (ProductID INTEGER PRIMARY KEY, Name TEXT)"))
        c.execute(text("""CREATE TABLE orders (OrderID INTEGER PRIMARY KEY, OrderDate DATE,
            CustomerID INTEGER REFERENCES customers(CustomerID), Freight REAL)"""))
        c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY,
            OrderID INTEGER REFERENCES orders(OrderID),
            ProductID INTEGER REFERENCES products(ProductID), UnitPrice REAL, Quantity INTEGER)"""))
        # 20 customers / products exist (above the count-worthiness floor); only some are
        # active per year, so distinct active counts still grow 2→4 YoY.
        for i in range(1, 21):
            c.execute(text("INSERT INTO customers VALUES (:i,:r)"), {"i": i, "r": "NSEW"[i % 4]})
            c.execute(text("INSERT INTO products VALUES (:i,:n)"), {"i": i, "n": f"P{i}"})
        orders = [(1,"2023-03-15",1),(2,"2023-06-15",1),(3,"2023-09-15",2),(4,"2023-12-15",2),
                  (5,"2024-02-15",1),(6,"2024-04-15",2),(7,"2024-06-15",3),(8,"2024-08-15",4),
                  (9,"2024-10-15",1),(10,"2024-11-15",2),(11,"2024-12-15",3),(12,"2024-12-20",4)]
        for oid, dt, cust in orders:
            c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,10.0)"), {"o": oid, "d": dt, "c": cust})
            c.execute(text("INSERT INTO order_lines VALUES (:l,:o,:p,20.0,5)"),
                      {"l": oid, "o": oid, "p": 1 + oid % 2})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _names(cfg):
    return [m.name for m in default_engine.get_bundle(cfg).model.all_measures()]


def test_count_measures_synthesized(star_growth_db):
    names = _names(star_growth_db)
    assert "Record Count" in names
    assert "Order Count" in names
    assert "Customer Count" in names
    assert "Product Count" in names


def test_distinct_counts_correct(star_growth_db):
    cust = default_engine.run(star_growth_db, QuerySpec(measures=["Customer Count"])).rows[0]["Customer Count"]
    orders = default_engine.run(star_growth_db, QuerySpec(measures=["Order Count"])).rows[0]["Order Count"]
    records = default_engine.run(star_growth_db, QuerySpec(measures=["Record Count"])).rows[0]["Record Count"]
    assert cust == 4            # distinct customers
    assert orders == 12         # distinct orders
    assert records == 12        # order-line rows


def test_count_role_and_ranking(star_growth_db):
    b = default_engine.get_bundle(star_growth_db)
    r = build_metric_ranking(b.model, b.catalog)
    assert r.profile("Order Count").role is MetricRole.COUNT
    assert r.profile("Customer Count").role is MetricRole.COUNT
    # Counts are attributed to the primary fact (so they lead its analysis), not the FK's table.
    fact = next(f for f in r.facts if "Customer Count" in r.ranked_for_fact(f.fact_entity))
    assert "Order Count" in r.ranked_for_fact(fact.fact_entity)


def test_customer_and_order_growth(star_growth_db):
    """Time Intelligence trends the counts → entity growth, no special-case logic."""
    cust = best_time_signal(star_growth_db, "Customer Count")
    order = best_time_signal(star_growth_db, "Order Count")
    assert cust is not None and cust.delta_pct == pytest.approx(100.0)   # 2 → 4 customers YoY
    assert order is not None and order.delta_pct == pytest.approx(100.0)  # 4 → 8 orders YoY
    assert cust.direction == "up"


def test_distinct_count_is_semi_additive(star_growth_db):
    """COUNT(DISTINCT) must be semi-additive — Time Intelligence recomputes per period, the
    yearly distinct counts (2, 4) are NOT the running sum a fully-additive measure would give."""
    b = default_engine.get_bundle(star_growth_db)
    from metric_engine.models import Additivity
    assert b.catalog.get("Customer Count").additivity is Additivity.SEMI_ADDITIVE
    assert b.catalog.get("Record Count").additivity is Additivity.FULLY_ADDITIVE


def test_record_count_sql_pandas_parity(tmp_path):
    """Record Count (COUNT of the grain) matches across the SQL and pandas backends."""
    import pandas as pd
    rows = [(f"2024-{m:02d}-15", 10.0 + m) for m in range(1, 13)]
    df = pd.DataFrame(rows, columns=["order_date", "amount"])
    csv = tmp_path / "c.csv"
    df.to_csv(csv, index=False)
    db = tmp_path / "c.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE sales (order_date DATE, amount REAL)"))
        for d, a in rows:
            c.execute(text("INSERT INTO sales VALUES (:d,:a)"), {"d": d, "a": a})
    eng.dispose()
    csv_n = default_engine.run(ConnectionConfig(kind=SourceKind.CSV, file_path=str(csv)),
                               QuerySpec(measures=["Record Count"])).rows[0]["Record Count"]
    sql_n = default_engine.run(ConnectionConfig(kind=SourceKind.SQLITE, database=str(db)),
                               QuerySpec(measures=["Record Count"])).rows[0]["Record Count"]
    assert csv_n == sql_n == 12
