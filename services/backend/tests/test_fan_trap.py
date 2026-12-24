"""
Fan-trap enforcement tests (Phase 22, slice 5).

Proves the runtime is numerically trustworthy: fan-out joins that would double-count an
additive/RowExpr/count measure are detected and either repaired (distinct-safe count,
sub-aggregation to the fact grain) or rejected — an inflated number can never render.
Safe queries are unaffected; SQL and pandas agree. Connector-agnostic.
"""
from __future__ import annotations

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from metric_engine.models import Additivity, AggregationPlan
from relationship_engine.models import (
    Cardinality,
    Relationship,
    RelationshipBasis,
    RelationshipGraph,
)
from runtime_query_engine import default_engine
from query_planner import Filter, OrderBy, QuerySpec, SortDir
from query_planner.models import (
    PlanValidationError,
    QueryPlan,
    ResolvedDimension,
    ResolvedFilter,
    ResolvedMeasure,
    FilterOp,
)
from relationship_engine.models import JoinStep
from semantic_model.models import Entity, SemanticModel
from fan_trap import enforce_fan_safety
from fan_trap.models import FanRepair


@pytest.fixture()
def header_line_db(tmp_path):
    """A header fact (orders: Freight) + a finer line fact (order_lines: price·qty) — the
    classic fan-trap shape. Region lives on the header; ProductName on the lines."""
    db = tmp_path / "fan.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE orders (OrderID INTEGER PRIMARY KEY, Region TEXT, Freight REAL)"))
        c.execute(text("""CREATE TABLE order_lines (
            LineID INTEGER PRIMARY KEY, OrderID INTEGER REFERENCES orders(OrderID),
            ProductName TEXT, UnitPrice REAL, Quantity INTEGER)"""))
        c.execute(text("INSERT INTO orders VALUES (1,'North',100),(2,'North',200),(3,'South',50)"))
        for lid, oid, p, up, q in [(1,1,'P1',10,2),(2,1,'P1',10,3),(3,1,'P2',5,1),
                                    (4,2,'P1',20,1),(5,3,'P2',8,4)]:
            c.execute(text("INSERT INTO order_lines VALUES (:l,:o,:p,:u,:q)"),
                      {"l": lid, "o": oid, "p": p, "u": up, "q": q})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


# ── detection + rejection (grouped fan) ───────────────────────────────────────────

def test_grouped_fan_is_rejected(header_line_db):
    """Freight (header) broken down by ProductName (finer) cannot be allocated → reject."""
    plan = default_engine.plan_only(header_line_db, QuerySpec(measures=["Freight"], dimensions=["Product Name"]))
    assert plan.fan_safe is False
    assert plan.fan_assessment["repair_strategy"] == FanRepair.REJECT.value


def test_inflated_kpi_cannot_render(header_line_db):
    """The runtime refuses to execute the unsafe plan — no inflated number reaches rendering."""
    with pytest.raises(PlanValidationError):
        default_engine.run(header_line_db, QuerySpec(measures=["Freight"], dimensions=["Product Name"]))


# ── repair: sub-aggregation (filter-only fan) ─────────────────────────────────────

def test_sub_aggregation_repairs_filter_fan(header_line_db):
    """SUM(Freight) by Region, filtered to orders containing P1: the join to lines fans the
    freight; sub-aggregation dedupes to the order grain → 300 (North), not the inflated 400."""
    spec = QuerySpec(measures=["Freight"], dimensions=["Region"],
                     filters=[Filter(field="Product Name", op=FilterOp.EQ, value="P1")],
                     order_by=[OrderBy(field="Region", direction=SortDir.ASC)])
    plan = default_engine.plan_only(header_line_db, spec)
    assert plan.fan_safe is True
    assert plan.fan_assessment["repair_strategy"] == FanRepair.SUB_AGGREGATION.value
    rows = default_engine.run(header_line_db, spec).rows
    north = next(r["Freight"] for r in rows if r["Region"] == "North")
    assert north == pytest.approx(300.0)         # deduped (100 + 200), not 400 (fan-inflated)


# ── safe queries unaffected + measures stay correct ───────────────────────────────

def test_safe_queries_unaffected(header_line_db):
    # Freight by Region (both on the header) — no fan.
    r = default_engine.run(header_line_db, QuerySpec(measures=["Freight"], dimensions=["Region"]))
    by = {x["Region"]: x["Freight"] for x in r.rows}
    assert by["North"] == pytest.approx(300.0) and by["South"] == pytest.approx(50.0)


def test_additive_and_rowexpr_correct(header_line_db):
    # Quantity (additive, line grain) total + Revenue (RowExpr) total — both exact.
    q = default_engine.run(header_line_db, QuerySpec(measures=["Quantity"])).rows[0]["Quantity"]
    rev = default_engine.run(header_line_db, QuerySpec(measures=["Revenue"])).rows[0]["Revenue"]
    assert q == 11                                # 2+3+1+1+4
    assert rev == pytest.approx(10*2 + 10*3 + 5*1 + 20*1 + 8*4)   # 107


def test_revenue_by_header_dimension_is_safe(header_line_db):
    """Revenue (line grain) by Region (header, N:1-reachable from lines) is fan-safe + correct."""
    spec = QuerySpec(measures=["Revenue"], dimensions=["Region"],
                     order_by=[OrderBy(field="Region", direction=SortDir.ASC)])
    plan = default_engine.plan_only(header_line_db, spec)
    assert plan.fan_safe is True
    by = {r["Region"]: r["Revenue"] for r in default_engine.run(header_line_db, spec).rows}
    assert by["North"] == pytest.approx(75.0) and by["South"] == pytest.approx(32.0)


# ── distinct-safe count repair (unit on the enforcer) ─────────────────────────────

def test_distinct_safe_count_repair():
    """A count that fans through a filter join → COUNT(DISTINCT fact_pk)."""
    model = SemanticModel(name="m", entities=[
        Entity(name="Order", table="orders", role="fact", grain="", primary_key=["OrderID"]),
        Entity(name="Line", table="order_lines", role="fact", grain="", primary_key=["LineID"]),
    ])
    graph = RelationshipGraph(relationships=[Relationship(
        from_table="order_lines", from_column="OrderID", to_table="orders", to_column="OrderID",
        cardinality=Cardinality.MANY_TO_ONE, basis=RelationshipBasis.DECLARED_FK, confidence=1.0)])
    plan = QueryPlan(
        base_table="orders",
        joins=[JoinStep(from_table="order_lines", from_column="OrderID",
                        to_table="orders", to_column="OrderID", cardinality=Cardinality.MANY_TO_ONE)],
        measures=[ResolvedMeasure(name="Orders", additivity=Additivity.FULLY_ADDITIVE,
                                  plan=AggregationPlan.agg("COUNT", "orders", "OrderID"))],
        dimensions=[ResolvedDimension(name="Region", table="orders", column="Region")],
        filters=[ResolvedFilter(table="order_lines", column="ProductName", op=FilterOp.EQ, value="P1")],
    )
    a = enforce_fan_safety(plan, model, graph)
    assert a.fan_trap_detected and a.repair_applied
    assert a.repair_strategy is FanRepair.DISTINCT_SAFE
    assert plan.measures[0].plan.func == "COUNT_DISTINCT"
    assert plan.measures[0].plan.column == "OrderID"


def test_ratio_is_fan_exempt():
    """A recomposed ratio SUM(a)/SUM(b) is unaffected by a fan (the factor cancels)."""
    model = SemanticModel(name="m", entities=[
        Entity(name="Order", table="orders", role="fact", grain="", primary_key=["OrderID"]),
        Entity(name="Line", table="order_lines", role="fact", grain="", primary_key=["LineID"]),
    ])
    graph = RelationshipGraph(relationships=[Relationship(
        from_table="order_lines", from_column="OrderID", to_table="orders", to_column="OrderID",
        cardinality=Cardinality.MANY_TO_ONE, basis=RelationshipBasis.DECLARED_FK, confidence=1.0)])
    ratio = AggregationPlan.arith("/", AggregationPlan.agg("SUM", "orders", "a"),
                                  AggregationPlan.agg("SUM", "orders", "b"))
    plan = QueryPlan(
        base_table="orders",
        joins=[JoinStep(from_table="order_lines", from_column="OrderID", to_table="orders",
                        to_column="OrderID", cardinality=Cardinality.MANY_TO_ONE)],
        measures=[ResolvedMeasure(name="Ratio", additivity=Additivity.NON_ADDITIVE, plan=ratio)],
        dimensions=[ResolvedDimension(name="X", table="order_lines", column="X")],
    )
    a = enforce_fan_safety(plan, model, graph)
    assert a.fan_trap_detected is False and plan.fan_safe is True


# ── SQL vs pandas parity (RowExpr/additive) ───────────────────────────────────────

def test_sql_pandas_parity(tmp_path):
    """The same flat data as a CSV (pandas backend) and a single SQLite table (SQL backend)
    must produce identical Revenue-by-region results."""
    rows = [("North", 10.0, 2), ("North", 10.0, 3), ("South", 8.0, 4)]
    df = pd.DataFrame(rows, columns=["region", "unit_price", "quantity"])
    csv = tmp_path / "flat.csv"
    df.to_csv(csv, index=False)
    db = tmp_path / "flat.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE sales (region TEXT, unit_price REAL, quantity INTEGER)"))
        for r in rows:
            c.execute(text("INSERT INTO sales VALUES (:a,:b,:c)"), {"a": r[0], "b": r[1], "c": r[2]})
    eng.dispose()

    csv_cfg = ConnectionConfig(kind=SourceKind.CSV, file_path=str(csv))
    sql_cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))
    spec = QuerySpec(measures=["Revenue"], dimensions=["Region"],
                     order_by=[OrderBy(field="Region", direction=SortDir.ASC)])
    csv_rows = {r["Region"]: round(r["Revenue"], 4) for r in default_engine.run(csv_cfg, spec).rows}
    sql_rows = {r["Region"]: round(r["Revenue"], 4) for r in default_engine.run(sql_cfg, spec).rows}
    assert csv_rows == sql_rows
    assert csv_rows["North"] == pytest.approx(10*2 + 10*3)   # 50
