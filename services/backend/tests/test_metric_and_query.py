"""
Metric engine + safe query planner tests (Phase 20, slices 5–6).

The decisive test compiles a plan to SQL and EXECUTES it against SQLite, proving the
ratio metric is recomposed (SUM/SUM) rather than averaged — the correctness guarantee.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind, get_connector
from metric_engine import Additivity, build_metric_catalog
from query_planner import (
    Filter,
    FilterOp,
    OrderBy,
    PlanValidationError,
    QuerySpec,
    SortDir,
    compile_select,
    plan_query,
)
from relationship_engine import build_relationship_graph
from schema_discovery import discover_source
from semantic_model import build_semantic_model


@pytest.fixture()
def engine(tmp_path):
    db = tmp_path / "shop.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, cost REAL, quantity INTEGER
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'A','North'),(2,'B','South'),(3,'C','North')"))
        # North: cust 1 & 3 ; South: cust 2
        rows = [
            (1, "2024-01-10", 1, 100.0, 60.0, 2),
            (2, "2024-01-20", 3, 200.0, 80.0, 4),   # North
            (3, "2024-02-05", 2, 300.0, 150.0, 6),  # South
            (4, "2024-02-15", 2, 100.0, 90.0, 1),   # South
        ]
        for r in rows:
            c.execute(text("INSERT INTO orders VALUES (:a,:b,:c,:d,:e,:f)"),
                      dict(zip("abcdef", r)))
    return eng


@pytest.fixture()
def model_bundle(engine, tmp_path):
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=str(tmp_path / "shop.db"))
    with get_connector(cfg) as conn:
        src = conn.introspect()
    profiles = discover_source(src)
    graph = build_relationship_graph(src, profiles)
    model = build_semantic_model(src, profiles, graph)
    catalog = build_metric_catalog(model)
    return model, catalog, graph


# ── metric engine ────────────────────────────────────────────────────────────────

def test_catalog_has_recomposed_ratio(model_bundle):
    _, catalog, _ = model_bundle
    margin = catalog.get("Margin %")
    assert margin is not None
    assert margin.additivity is Additivity.NON_ADDITIVE
    # plan must be a division of two aggregate sub-plans (recomposition), not AVG.
    assert margin.plan.kind == "arith" and margin.plan.op == "/"
    assert margin.plan.left.tables() and margin.plan.right.tables()
    revenue = catalog.get("Revenue")
    assert revenue.additivity is Additivity.FULLY_ADDITIVE
    assert revenue.plan.kind == "agg" and revenue.plan.func == "SUM"


# ── planning / validation ─────────────────────────────────────────────────────────

def test_validation_rejects_unknown_names(model_bundle):
    model, catalog, graph = model_bundle
    with pytest.raises(PlanValidationError):
        plan_query(QuerySpec(measures=["Nope"]), model, catalog, graph)
    with pytest.raises(PlanValidationError):
        plan_query(QuerySpec(measures=["Revenue"], dimensions=["Ghost"]), model, catalog, graph)


def test_plan_resolves_cross_table_join(model_bundle):
    model, catalog, graph = model_bundle
    spec = QuerySpec(measures=["Revenue"], dimensions=["Region"])
    plan = plan_query(spec, model, catalog, graph)
    assert plan.base_table == "orders"
    # Region lives on customers → planner must add the orders→customers join.
    assert any(s.to_table == "customers" for s in plan.joins)


# ── execution: the correctness proof ──────────────────────────────────────────────

def test_revenue_by_region_executes(model_bundle, engine):
    model, catalog, graph = model_bundle
    spec = QuerySpec(measures=["Revenue"], dimensions=["Region"],
                     order_by=[OrderBy(field="Revenue", direction=SortDir.DESC)])
    plan = plan_query(spec, model, catalog, graph)
    stmt = compile_select(plan, dialect="sqlite")
    with engine.connect() as c:
        result = {row[0]: row[1] for row in c.execute(stmt).all()}
    # North = 100+200 = 300 ; South = 300+100 = 400
    assert result == {"North": 300.0, "South": 400.0}


def test_margin_is_recomposed_not_averaged(model_bundle, engine):
    """
    The headline correctness test. South rows have margins 50% and 10%.
    AVG(margin) would be 30%. The CORRECT margin is SUM(profit)/SUM(revenue) =
    (150+10)/(300+100) = 160/400 = 40%. We assert the planner yields 40%.
    """
    model, catalog, graph = model_bundle
    spec = QuerySpec(measures=["Margin %"], dimensions=["Region"])
    plan = plan_query(spec, model, catalog, graph)
    stmt = compile_select(plan, dialect="sqlite")
    with engine.connect() as c:
        result = {row[0]: round(row[1], 4) for row in c.execute(stmt).all()}
    # North profit = (100-60)+(200-80)=160 ; rev=300 → 0.5333
    # South profit = (300-150)+(100-90)=160 ; rev=400 → 0.40  (NOT the 0.30 average)
    assert result["South"] == 0.4
    assert result["North"] == round(160 / 300, 4)


def test_filter_is_parameterized_and_correct(model_bundle, engine):
    model, catalog, graph = model_bundle
    spec = QuerySpec(
        measures=["Revenue"],
        dimensions=["Region"],
        filters=[Filter(field="Region", op=FilterOp.EQ, value="South")],
    )
    plan = plan_query(spec, model, catalog, graph)
    stmt = compile_select(plan, dialect="sqlite")
    # Compiled SQL must bind the value as a parameter, not inline it.
    compiled = stmt.compile()
    assert "South" not in str(compiled)  # value is parameterized, not interpolated
    with engine.connect() as c:
        rows = c.execute(stmt).all()
    assert rows == [("South", 400.0)]
