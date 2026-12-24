"""
Calculated-measure synthesis tests (Phase 22, slice 1).

Proves the keystone: a line-item fact with no Revenue column gains a correct
Revenue = SUM(price * qty * (1 - discount)) measure — the row-level product aggregated,
never product-of-sums — on both execution paths (SQL compiler + pandas runtime). When a
unit-cost column exists, Profit and Margin % follow via the derived-metric recomposition.
"""
from __future__ import annotations

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from query_planner import OrderBy, QuerySpec, SortDir
from runtime_query_engine import default_engine


@pytest.fixture()
def lineitem_db(tmp_path):
    """An order-lines fact: UnitPrice, Quantity, Discount, plus a Category dim to slice by."""
    db = tmp_path / "li.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (category_id INTEGER PRIMARY KEY, name TEXT)"))
        c.execute(text("""CREATE TABLE order_lines (
            line_id INTEGER PRIMARY KEY,
            category_id INTEGER REFERENCES categories(category_id),
            UnitPrice REAL, Quantity INTEGER, Discount REAL, UnitCost REAL
        )"""))
        c.execute(text("INSERT INTO categories VALUES (1,'A'),(2,'B')"))
        rows = [(10.0, 2, 0.0, 6.0), (20.0, 3, 0.10, 12.0),
                (5.0, 10, 0.0, 3.0), (8.0, 5, 0.50, 4.0)]
        for i, (p, q, d, cst) in enumerate(rows, 1):
            cat = 1 if i <= 2 else 2
            c.execute(text("INSERT INTO order_lines VALUES (:i,:c,:p,:q,:d,:k)"),
                      {"i": i, "c": cat, "p": p, "q": q, "d": d, "k": cst})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


_EXPECTED_REVENUE = 10*2*1 + 20*3*0.9 + 5*10*1 + 8*5*0.5   # 154.0
_EXPECTED_COST = 6*2 + 12*3 + 3*10 + 4*5                    # 98.0


def test_revenue_synthesized_and_correct(lineitem_db):
    bundle = default_engine.get_bundle(lineitem_db)
    names = [m.name for m in bundle.model.all_measures()]
    assert "Revenue" in names, "Revenue should be synthesized from price×qty×(1−discount)"
    r = default_engine.run(lineitem_db, QuerySpec(measures=["Revenue"]))
    assert r.rows[0]["Revenue"] == pytest.approx(_EXPECTED_REVENUE)


def test_revenue_is_not_product_of_sums(lineitem_db):
    """The correctness guarantee: SUM(price*qty) ≠ SUM(price)*SUM(qty)."""
    r = default_engine.run(lineitem_db, QuerySpec(measures=["Revenue"]))
    wrong = (10 + 20 + 5 + 8) * (2 + 3 + 10 + 5)  # product-of-sums
    assert r.rows[0]["Revenue"] != wrong


def test_revenue_grouped_by_dimension(lineitem_db):
    r = default_engine.run(lineitem_db, QuerySpec(
        measures=["Revenue"], dimensions=["Name"],
        order_by=[OrderBy(field="Name", direction=SortDir.ASC)]))
    by = {row["Name"]: row["Revenue"] for row in r.rows}
    assert by["A"] == pytest.approx(10*2*1 + 20*3*0.9)   # 74.0
    assert by["B"] == pytest.approx(5*10*1 + 8*5*0.5)    # 70.0


def test_profit_and_margin_when_cost_present(lineitem_db):
    bundle = default_engine.get_bundle(lineitem_db)
    names = [m.name for m in bundle.model.all_measures()]
    assert "Cost" in names and "Profit" in names and "Margin %" in names
    r = default_engine.run(lineitem_db, QuerySpec(measures=["Profit", "Margin %"]))
    assert r.rows[0]["Profit"] == pytest.approx(_EXPECTED_REVENUE - _EXPECTED_COST)  # 144-98 = 46
    # Margin % recomposed = SUM(profit)/SUM(revenue), never AVG of per-row ratios.
    assert r.rows[0]["Margin %"] == pytest.approx(
        (_EXPECTED_REVENUE - _EXPECTED_COST) / _EXPECTED_REVENUE)  # 46/144


def test_pandas_path_synthesizes_revenue(tmp_path):
    df = pd.DataFrame({
        "unit_price": [10.0, 20.0, 5.0, 8.0],
        "quantity": [2, 3, 10, 5],
        "discount": [0.0, 0.1, 0.0, 0.5],
        "region": ["N", "N", "S", "S"],
    })
    p = tmp_path / "lines.csv"
    df.to_csv(p, index=False)
    cfg = ConnectionConfig(kind=SourceKind.CSV, file_path=str(p))
    bundle = default_engine.get_bundle(cfg)
    assert "Revenue" in [m.name for m in bundle.model.all_measures()]
    r = default_engine.run(cfg, QuerySpec(measures=["Revenue"]))
    assert r.rows[0]["Revenue"] == pytest.approx(_EXPECTED_REVENUE)
