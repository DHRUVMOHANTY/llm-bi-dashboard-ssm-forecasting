"""
Metric intelligence tests (Phase 22, slice 2).

Proves measures become semantically ranked business metrics: strategic currency metrics
(Revenue, Profit) outrank operational volume (Quantity), a raw ratio column (Discount)
never outranks a real volume, headline selection is deterministic, and the dashboard +
presentation + narrative all consume the ranking (Revenue leads, not an arbitrary column).
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from metric_intelligence import build_metric_ranking
from metric_intelligence.models import MetricRole
from runtime_query_engine import default_engine


@pytest.fixture()
def sales_db(tmp_path):
    """Order-lines fact with price/qty/discount/cost → Revenue, Profit, Margin %; a Category dim."""
    db = tmp_path / "sales.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (category_id INTEGER PRIMARY KEY, name TEXT)"))
        c.execute(text("""CREATE TABLE order_lines (
            line_id INTEGER PRIMARY KEY, order_date DATE,
            category_id INTEGER REFERENCES categories(category_id),
            UnitPrice REAL, Quantity INTEGER, Discount REAL, UnitCost REAL
        )"""))
        c.execute(text("INSERT INTO categories VALUES (1,'A'),(2,'B')"))
        rid = 1
        for month in range(1, 9):
            for cat, p, q, d, k in [(1, 10.0, 5, 0.0, 6.0), (2, 20.0, 3, 0.1, 12.0)]:
                c.execute(text("INSERT INTO order_lines VALUES (:i,:dt,:c,:p,:q,:d,:k)"),
                          {"i": rid, "dt": f"2024-{month:02d}-15", "c": cat,
                           "p": p, "q": q, "d": d, "k": k})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _ranking(cfg):
    b = default_engine.get_bundle(cfg)
    return build_metric_ranking(b.model, b.catalog)


def test_revenue_outranks_quantity(sales_db):
    r = _ranking(sales_db)
    assert r.score("Revenue") > r.score("Quantity")
    assert r.profile("Revenue").role is MetricRole.DERIVED_STRATEGIC
    assert r.profile("Quantity").role is MetricRole.OPERATIONAL_VOLUME


def test_derived_strategic_outranks_operational(sales_db):
    r = _ranking(sales_db)
    # Every tier-1 strategic metric outranks every tier-3 operational one.
    strategic = [p.importance_score for p in r.profiles if p.tier == 1]
    operational = [p.importance_score for p in r.profiles if p.role is MetricRole.OPERATIONAL_VOLUME]
    assert strategic and operational
    assert min(strategic) > max(operational)
    # Profit (derived) and Margin % (ratio) both outrank Quantity.
    assert r.score("Profit") > r.score("Quantity")
    assert r.score("Margin %") > r.score("Quantity")


def test_raw_ratio_does_not_outrank_volume(sales_db):
    """Discount is a stored ratio column — supporting, never a strategic ratio."""
    r = _ranking(sales_db)
    assert r.profile("Discount").role is MetricRole.RATIO_RAW
    assert r.score("Discount") < r.score("Quantity")
    assert r.score("Discount") < r.score("Margin %")


def test_headline_is_deterministic(sales_db):
    r1 = _ranking(sales_db)
    r2 = _ranking(sales_db)
    fact = next(f for f in r1.facts if f.headline_measure)
    assert fact.headline_measure == "Revenue"
    # Same model → identical headline + secondary order.
    f2 = r2.fact(fact.fact_entity)
    assert (fact.headline_measure, fact.secondary_measures) == (f2.headline_measure, f2.secondary_measures)


def test_dashboard_consumes_ranking(sales_db):
    from query_dashboard.builder import build_query_dashboard
    d = build_query_dashboard(sales_db, verbosity="medium")
    kpi_titles = [w["title"] for w in d["widgets"] if w["type"] == "kpi"]
    assert kpi_titles and kpi_titles[0] == "Revenue", f"top KPI should be Revenue, got {kpi_titles}"


def test_findings_weight_by_importance(sales_db):
    """Narrative prioritization: the leading finding is about the headline measure."""
    from semantic_cognition_adapter import derive_findings
    fb = derive_findings(sales_db)
    non_forecast = [f for f in fb.findings if f.kind != "forecast"]
    assert non_forecast and non_forecast[0].column == "Revenue"


def test_presentation_consumes_ranking(sales_db):
    import asyncio
    from query_presentation import build_query_presentation
    deck = build_query_presentation(sales_db, verbosity="detailed")
    blob = str(deck).lower()
    assert "revenue" in blob, "the deck should foreground the headline measure"
