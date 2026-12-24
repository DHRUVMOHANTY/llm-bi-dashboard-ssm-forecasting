"""
Semantic validation tests (Phase 22, slice 3).

Proves the validation gate keeps only sound, high-quality widgets: invalid join paths and
low-quality dimensions are rejected, weak widgets are repaired before being dropped,
dimension quality is graded and deterministic, and a generated dashboard has no empty
charts / 0-row tables / nonsense pairings. Connector-agnostic — runs through the engine.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from metric_intelligence import build_metric_ranking
from runtime_query_engine import default_engine
from semantic_model.models import Dimension, FieldRef
from semantic_validation import (
    plan_validated_charts,
    repair_widget,
    score_dimension,
    validate_widget,
)
from semantic_validation.models import RepairKind


@pytest.fixture()
def validation_db(tmp_path):
    """Order lines + a customer dim (Region good, Address bad) + an unrelated warehouse."""
    db = tmp_path / "val.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY, Region TEXT, Address TEXT)"))
        c.execute(text("CREATE TABLE warehouses (WarehouseID INTEGER PRIMARY KEY, WarehouseCity TEXT)"))
        c.execute(text("""CREATE TABLE order_lines (
            LineID INTEGER PRIMARY KEY, OrderDate DATE,
            CustomerID INTEGER REFERENCES customers(CustomerID),
            UnitPrice REAL, Quantity INTEGER, Discount REAL
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'North','1 A St'),(2,'South','2 B Rd')"))
        c.execute(text("INSERT INTO warehouses VALUES (1,'Hub')"))
        rid = 1
        for month in range(1, 9):
            for cust in (1, 2):
                c.execute(text("INSERT INTO order_lines VALUES (:i,:d,:c,10.0,5,0.0)"),
                          {"i": rid, "d": f"2024-{month:02d}-10", "c": cust})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _ctx(cfg):
    b = default_engine.get_bundle(cfg)
    return b, build_metric_ranking(b.model, b.catalog)


def _validate(cfg, metric, dimension, **kw):
    b, r = _ctx(cfg)
    return validate_widget(config=cfg, model=b.model, catalog=b.catalog, graph=b.graph,
                           ranking=r, metric=metric, dimension=dimension,
                           widget_type=kw.pop("widget_type", "chart"), **kw)


def test_good_pairing_is_valid(validation_db):
    v = _validate(validation_db, "Revenue", "Region", chart_type="bar")
    assert v.valid and v.score > 0.5


def test_low_quality_dimension_rejected(validation_db):
    v = _validate(validation_db, "Revenue", "Address", chart_type="bar")
    assert not v.valid
    assert "low dimension quality" in v.issues


def test_invalid_join_path_rejected(validation_db):
    """A dimension on an unrelated table has no join path → rejected, not rendered."""
    v = _validate(validation_db, "Revenue", "Warehouse City", chart_type="bar")
    assert not v.valid
    assert "no join path" in v.issues


def test_repair_swaps_to_better_dimension(validation_db):
    b, r = _ctx(validation_db)
    rep = repair_widget(config=validation_db, model=b.model, catalog=b.catalog, graph=b.graph,
                        ranking=r, metric="Revenue", dimension="Address", widget_type="chart",
                        chart_type="bar", is_time=False, time_grain="month",
                        dim_candidates=["Region", "Address"], metric_candidates=["Revenue"],
                        time_dim=None)
    assert rep is not None and rep.valid
    assert rep.repair.kind is RepairKind.ALT_DIMENSION
    assert rep.dimension == "Region"


def test_dimension_quality_ordering_and_determinism():
    region = Dimension(name="Region", kind="geographic", cardinality=5,
                       ref=FieldRef(entity="Customer", table="customers", column="Region"))
    address = Dimension(name="Address", kind="descriptive", cardinality=200,
                        ref=FieldRef(entity="Customer", table="customers", column="Address"))
    assert score_dimension(region) > score_dimension(address)
    assert score_dimension(address) < 0.3
    # Deterministic.
    assert score_dimension(region) == score_dimension(region)


def test_empty_or_weak_chart_is_repaired_or_dropped(validation_db):
    """plan_validated_charts never emits an Address breakdown; it repairs to Region."""
    b, r = _ctx(validation_db)
    specs, report = plan_validated_charts(
        config=validation_db, model=b.model, catalog=b.catalog, graph=b.graph, ranking=r,
        measures=["Revenue", "Quantity"], dimensions=["Address", "Region"], time_dim=None, cap=4)
    dims_used = {d for _, d, _, _ in specs}
    assert "Address" not in dims_used
    assert all(s for s in specs)  # every surviving spec is concrete


def test_dashboard_has_no_empty_or_zero_rows(validation_db):
    from query_dashboard.builder import build_query_dashboard
    d = build_query_dashboard(validation_db, verbosity="medium")
    charts = [w for w in d["widgets"] if w["type"] == "chart"]
    assert charts, "expected at least one valid chart"
    for w in charts:
        assert w["computedData"].get("categories"), f"empty chart slipped through: {w['title']}"
    for w in d["widgets"]:
        if w["type"] == "table":
            assert w["computedData"].get("total", 0) > 0, "0-row table slipped through"
    assert "validation" in d  # explainability metadata present
