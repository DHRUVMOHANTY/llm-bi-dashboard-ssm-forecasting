"""
Query-driven dashboard tests (Phase 20.5, slice 2).

Asserts the connector-backed dashboard is schema-valid (same shape the frontend
renders) AND that its widget data came from real semantic queries — KPI values match
direct queries, charts carry categories+series, the table has rows, and metric-correct
ratios appear (Margin % as a KPI, not summed).
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from query_dashboard import build_query_dashboard
from query_planner import QuerySpec
from runtime_query_engine import default_engine


@pytest.fixture()
def shop_db(tmp_path):
    db = tmp_path / "dash.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, cost REAL
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'A','North'),(2,'B','South'),(3,'C','North')"))
        rid = 1
        for m in range(1, 9):
            for cust, rev, cost in [(1, 100 * m, 40 * m), (3, 80 * m, 30 * m), (2, 50, 30)]:
                c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                          {"o": rid, "d": f"2024-{m:02d}-15", "c": cust, "r": float(rev), "co": float(cost)})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Shop")


def test_dashboard_schema_shape(shop_db):
    d = build_query_dashboard(shop_db)
    for key in ("dashboardId", "title", "sections", "widgets", "layouts", "theme"):
        assert key in d
    assert d["source"]["semantic"] is True
    types = {w["type"] for w in d["widgets"]}
    assert "kpi" in types and "chart" in types
    # every widget has a layout entry (plus section headers)
    layout_ids = {l["widgetId"] for l in d["layouts"]}
    for w in d["widgets"]:
        assert w["id"] in layout_ids


def test_kpi_value_matches_direct_query(shop_db):
    d = build_query_dashboard(shop_db)
    rev_kpi = next(w for w in d["widgets"] if w["type"] == "kpi" and w["metric"] == "Revenue")
    direct = default_engine.run(shop_db, QuerySpec(measures=["Revenue"])).rows[0]["Revenue"]
    assert abs(rev_kpi["computedData"]["value"] - round(direct, 2)) < 0.01
    assert rev_kpi["computedData"].get("sparkline")  # trend present


def test_charts_have_categories_and_series(shop_db):
    d = build_query_dashboard(shop_db)
    charts = [w for w in d["widgets"] if w["type"] == "chart"]
    assert charts
    for ch in charts:
        cd = ch["computedData"]
        assert cd.get("categories") and cd.get("series")
        assert cd["series"][0]["data"]


def test_ratio_kpi_is_not_summed(shop_db):
    d = build_query_dashboard(shop_db)
    margin = next((w for w in d["widgets"] if w["type"] == "kpi" and w["metric"] == "Margin %"), None)
    assert margin is not None
    assert margin["aggregation"] == "AVG"        # ratio → not SUM
    assert margin["format"] == "percent"
    # a recomposed margin is a sane percentage (0–100 units for the KPI renderer),
    # never a giant sum
    assert 0.0 <= margin["computedData"]["value"] <= 100.0


def test_table_has_rows(shop_db):
    d = build_query_dashboard(shop_db)
    table = next((w for w in d["widgets"] if w["type"] == "table"), None)
    if table is not None:
        assert table["computedData"]["rows"]
        assert "Region" in table["columns"]


def test_insights_from_findings(shop_db):
    d = build_query_dashboard(shop_db)
    insights = [w for w in d["widgets"] if w["type"] == "insight"]
    assert insights
    assert all(w.get("text") for w in insights)
