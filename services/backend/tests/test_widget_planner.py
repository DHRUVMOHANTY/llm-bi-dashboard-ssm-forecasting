"""
Intent-aware widget tests (Phase 22.5, slice 4).

Proves each theme renders its section-specific widgets when (and only when) the model
supports it: profitability (with cost), customer, inventory, forecast, growth; support
gating drops profitability on a cost-free model; selection is deterministic; and the
Northwind executive prompt yields the expected covered sections. Connector-agnostic.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from query_dashboard.builder import build_query_dashboard

SPEC_PROMPT = ("sales performance, revenue growth, customer contribution, product "
               "profitability, inventory health, demand forecasting; risks and opportunities")


@pytest.fixture()
def full_db(tmp_path):
    """Cost-bearing line items (→ Revenue/Profit/Margin) + product stock levels (→ inventory)
    + customers (→ customer count) over 24 months (→ forecast/growth)."""
    db = tmp_path / "full.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (CategoryID INTEGER PRIMARY KEY, CategoryName TEXT)"))
        c.execute(text("""CREATE TABLE products (ProductID INTEGER PRIMARY KEY,
            CategoryID INTEGER REFERENCES categories(CategoryID), ProductName TEXT,
            UnitsInStock INTEGER, ReorderLevel INTEGER)"""))
        c.execute(text("""CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY,
            CompanyName TEXT, Country TEXT, Region TEXT)"""))
        c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY, OrderDate DATE,
            ProductID INTEGER REFERENCES products(ProductID),
            CustomerID INTEGER REFERENCES customers(CustomerID),
            UnitPrice REAL, Quantity INTEGER, UnitCost REAL)"""))
        c.execute(text("INSERT INTO categories VALUES (1,'Beverages'),(2,'Produce'),(3,'Dairy')"))
        for i in range(1, 21):
            c.execute(text("INSERT INTO products VALUES (:i,:cat,:n,:s,:r)"),
                      {"i": i, "cat": 1 + i % 3, "n": f"Product {i}",
                       "s": 5 + (i * 7) % 90, "r": 10})
        for i in range(1, 26):
            c.execute(text("INSERT INTO customers VALUES (:i,:n,:co,:r)"),
                      {"i": i, "n": f"Customer {i}", "co": ["USA", "UK", "France"][i % 3],
                       "r": f"R{i % 5}"})
        lid = 1
        for month in range(24):
            for k in range(12):
                c.execute(text("""INSERT INTO order_lines
                    VALUES (:l,:d,:p,:cust,:pr,:q,:co)"""),
                    {"l": lid, "d": f"{2023 + month // 12}-{1 + month % 12:02d}-15",
                     "p": 1 + lid % 20, "cust": 1 + lid % 25,
                     "pr": 25.0 + k, "q": 2 + k % 5, "co": 12.0 + k})
                lid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


@pytest.fixture()
def no_cost_db(tmp_path):
    """Same shape but NO cost column → profitability genuinely unsupported."""
    db = tmp_path / "nocost.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (CategoryID INTEGER PRIMARY KEY, CategoryName TEXT)"))
        c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY, OrderDate DATE,
            CategoryID INTEGER REFERENCES categories(CategoryID),
            UnitPrice REAL, Quantity INTEGER)"""))
        c.execute(text("INSERT INTO categories VALUES (1,'A'),(2,'B'),(3,'C')"))
        for i in range(1, 121):
            c.execute(text("INSERT INTO order_lines VALUES (:l,:d,:cat,:p,:q)"),
                      {"l": i, "d": f"2024-{1 + i % 12:02d}-15", "cat": 1 + i % 3,
                       "p": 20.0 + i, "q": 2 + i % 5})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _explain(cfg, prompt=SPEC_PROMPT):
    d = build_query_dashboard(cfg, verbosity="detailed", prompt=prompt)
    return d, {e["section"]: e for e in d["sectionWidgets"]}


def _section_widget_titles(d, section_id):
    return [w.get("title", "") for w in d["widgets"] if w.get("section") == section_id]


def test_profitability_section_when_cost_present(full_db):
    d, ex = _explain(full_db)
    assert "profitability" in ex
    sel = ex["profitability"]["selected_widgets"]
    assert "Profit" in sel or "Margin" in sel
    assert any("Contributor" in s for s in sel)            # top/bottom contributors


def test_profitability_dropped_without_cost(no_cost_db):
    d, ex = _explain(no_cost_db)
    sections = [s["id"] for s in d["sections"]]
    assert "profitability" not in sections                 # never a fake section
    if "profitability" in ex:                              # if recorded, it's unsupported
        assert ex["profitability"]["selected_widgets"] == []


def test_customer_section(full_db):
    d, ex = _explain(full_db)
    assert "customer_analysis" in ex
    assert "Customer Contribution" in ex["customer_analysis"]["selected_widgets"]


def test_inventory_section(full_db):
    d, ex = _explain(full_db)
    assert "inventory_health" in ex
    sel = ex["inventory_health"]["selected_widgets"]
    assert "Inventory Level" in sel
    assert any("Stock" in s for s in sel)


def test_growth_section_has_trend_chart(full_db):
    d, ex = _explain(full_db)
    assert "growth_analysis" in ex
    assert "Trend Chart" in ex["growth_analysis"]["selected_widgets"]


def test_no_unit_price_led_section(full_db):
    """No section may be led by an operational per-unit metric."""
    d, _ = _explain(full_db)
    for w in d["widgets"]:
        if w["type"] == "chart":
            assert "unit price" not in str(w.get("yAxis", "")).lower()


def test_explainability_shape(full_db):
    d, _ = _explain(full_db)
    for e in d["sectionWidgets"]:
        assert {"section", "support_score", "selected_widgets", "rejected_widgets", "reason"} <= e.keys()


def test_deterministic(full_db):
    a, _ = _explain(full_db)
    b, _ = _explain(full_db)
    assert [w["id"] for w in a["widgets"]] == [w["id"] for w in b["widgets"]]


def test_northwind_prompt_coverage():
    import os
    if not os.path.exists("/app/data/northwind.db"):
        return
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
    d, ex = _explain(cfg)
    sections = [s["id"] for s in d["sections"]]
    # Forecast section requires server-side forecasts (slice 5) — not passed here, so it's
    # covered separately in test_forecast_section.py.
    for expected in ("growth_analysis", "customer_analysis", "product_analysis",
                     "inventory_health"):
        assert expected in sections, f"missing {expected}: {sections}"
    # Northwind has no cost → profitability must NOT be faked.
    assert "profitability" not in sections
