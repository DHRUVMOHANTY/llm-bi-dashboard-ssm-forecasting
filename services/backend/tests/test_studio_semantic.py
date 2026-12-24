"""
Semantic studio tests (Phase 20.5, slice 5).

Proves the prompt resolves against the model's business vocabulary (Revenue, Margin %,
Region — not CSV columns) and that focus leads the generated surface. Generation goes
through the unified builders.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from query_dashboard import build_query_dashboard
from runtime_query_engine import default_engine
from studio_semantic import resolve_semantic_focus


@pytest.fixture()
def biz_db(tmp_path):
    db = tmp_path / "studio.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT, segment TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, cost REAL
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'A','North','SMB'),(2,'B','South','Ent'),(3,'C','North','SMB')"))
        rid = 1
        for m in range(1, 9):
            for cust, rev in [(1, 100 * m), (3, 80 * m), (2, 50)]:
                c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                          {"o": rid, "d": f"2024-{m:02d}-15", "c": cust, "r": float(rev), "co": 40.0 * m})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Studio")


def test_focus_resolves_to_model_nodes(biz_db):
    b = default_engine.get_bundle(biz_db)
    focus = resolve_semantic_focus("show me margin and revenue by region, monthly", b.model, b.catalog)
    assert "Revenue" in focus.measures
    assert "Margin %" in focus.measures          # ratio resolved by name, not a CSV column
    assert "Region" in focus.dimensions
    assert focus.time_grain == "month"


def test_focus_entity_mention(biz_db):
    b = default_engine.get_bundle(biz_db)
    focus = resolve_semantic_focus("how are my customers doing by segment", b.model, b.catalog)
    assert "Customer" in focus.entities
    assert "Segment" in focus.dimensions


def test_unrelated_prompt_resolves_empty(biz_db):
    b = default_engine.get_bundle(biz_db)
    focus = resolve_semantic_focus("hello there", b.model, b.catalog)
    assert focus.measures == [] and focus.dimensions == []


def test_focus_leads_dashboard(biz_db):
    b = default_engine.get_bundle(biz_db)
    focus = resolve_semantic_focus("focus on margin by segment", b.model, b.catalog)
    d = build_query_dashboard(biz_db, focus_measures=focus.measures, focus_dimensions=focus.dimensions)
    kpis = [w for w in d["widgets"] if w["type"] == "kpi"]
    # the prompt-focused measure (Margin %) should lead the KPI set
    assert kpis[0]["metric"] == "Margin %"
    # a chart should break down by the focused dimension (Segment)
    charts = [w for w in d["widgets"] if w["type"] == "chart"]
    assert any(c.get("xAxis") == "Segment" for c in charts)
