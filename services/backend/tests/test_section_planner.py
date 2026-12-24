"""
Section planner + KPI hierarchy tests (Phase 22.5, slice 2).

Proves the two slice-2 contracts:
  • KPI ordering — strategic metrics (Revenue/Profit/Margin) always lead; no operational
    metric (Unit Price/Quantity) ever outranks a strategic one; revenue is first.
  • Section planning — section_score = intent_priority × model_support; unsupported themes
    are recorded but not rendered; prompt coverage reflects what the model can answer.
Uses a synthetic line-item model so the assertions are connector-agnostic, plus a Northwind
end-to-end check.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from dashboard_intelligence import parse_dashboard_intent, plan_kpis, plan_sections
from dashboard_intelligence.models import DashboardTheme as T
from data_connectors import ConnectionConfig, SourceKind
from metric_intelligence import build_metric_ranking
from metric_intelligence.models import MetricRole
from runtime_query_engine import default_engine


@pytest.fixture()
def sales_db(tmp_path):
    """Line items with price+qty+cost (→ Revenue/Profit/Margin) + categories; no inventory."""
    db = tmp_path / "sales.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (CategoryID INTEGER PRIMARY KEY, CategoryName TEXT)"))
        c.execute(text("""CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY,
            CustomerName TEXT, Country TEXT)"""))
        c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY, OrderDate DATE,
            CategoryID INTEGER REFERENCES categories(CategoryID),
            CustomerID INTEGER REFERENCES customers(CustomerID),
            UnitPrice REAL, Quantity INTEGER, UnitCost REAL)"""))
        c.execute(text("INSERT INTO categories VALUES (1,'Beverages'),(2,'Produce'),(3,'Dairy')"))
        for i in range(1, 21):
            c.execute(text("INSERT INTO customers VALUES (:i,:n,:co)"),
                      {"i": i, "n": f"Customer {i}", "co": ["USA", "UK", "France"][i % 3]})
        for i in range(1, 61):
            c.execute(text("""INSERT INTO order_lines
                VALUES (:l,:d,:cat,:cust,:p,:q,:cost)"""),
                {"l": i, "d": f"2024-{1 + i % 12:02d}-15", "cat": 1 + i % 3,
                 "cust": 1 + i % 20, "p": 20.0 + i, "q": 3 + i % 5, "cost": 10.0 + i})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _ranking(cfg):
    b = default_engine.get_bundle(cfg)
    return b.model, b.catalog, build_metric_ranking(b.model, b.catalog)


# ── KPI hierarchy ─────────────────────────────────────────────────────────────────

def test_strategic_metric_leads_kpi_row(sales_db):
    model, catalog, ranking = _ranking(sales_db)
    intent = parse_dashboard_intent("executive revenue dashboard")
    kpis = plan_kpis(model, catalog, ranking, intent, limit=6)
    assert kpis, "expected KPIs"
    profiles = {p.name: p for p in ranking.profiles}
    # First KPI must be a strategic (tier 1) currency metric.
    assert profiles[kpis[0]].tier == 1
    assert profiles[kpis[0]].role in (MetricRole.DERIVED_STRATEGIC, MetricRole.CURRENCY_ADDITIVE)


def test_no_operational_outranks_strategic(sales_db):
    model, catalog, ranking = _ranking(sales_db)
    intent = parse_dashboard_intent("dashboard")
    kpis = plan_kpis(model, catalog, ranking, intent, limit=8)
    profiles = {p.name: p for p in ranking.profiles}
    last_strategic = max((i for i, n in enumerate(kpis)
                          if profiles[n].tier in (1, 2)), default=-1)
    first_operational = next((i for i, n in enumerate(kpis)
                              if profiles[n].role in (MetricRole.OPERATIONAL_VOLUME,
                                                      MetricRole.PER_UNIT)), len(kpis))
    assert last_strategic < first_operational, f"operational outranked strategic: {kpis}"


def test_per_unit_excluded_from_default_kpi_row(sales_db):
    """Unit Price (per-unit) was the noise burying Revenue — it must not be a default KPI."""
    model, catalog, ranking = _ranking(sales_db)
    intent = parse_dashboard_intent("dashboard")
    kpis = plan_kpis(model, catalog, ranking, intent, limit=10)
    profiles = {p.name: p for p in ranking.profiles}
    assert all(profiles[n].role is not MetricRole.PER_UNIT for n in kpis)


# ── section planning ──────────────────────────────────────────────────────────────

def test_section_score_is_priority_times_support(sales_db):
    model, catalog, ranking = _ranking(sales_db)
    fb_findings = []
    intent = parse_dashboard_intent("revenue growth and profitability dashboard")
    plan = plan_sections(intent, model, catalog, ranking, fb_findings)
    for s in plan.sections:
        assert s.score == pytest.approx(round(s.intent_priority * s.model_support, 4))


def test_inventory_section_dropped_when_no_stock_measure(sales_db):
    """sales_db has no inventory levels → an inventory request can't be answered."""
    model, catalog, ranking = _ranking(sales_db)
    intent = parse_dashboard_intent("inventory health dashboard")
    plan = plan_sections(intent, model, catalog, ranking, [])
    inv = plan.by_theme(T.INVENTORY.value)
    assert inv is not None and not inv.supported          # recorded, but not rendered
    assert "inventory" not in plan.covered_themes
    assert plan.prompt_coverage < 1.0                     # coverage reflects the gap


def test_profitability_supported_with_margin(sales_db):
    model, catalog, ranking = _ranking(sales_db)
    intent = parse_dashboard_intent("product profitability dashboard")
    plan = plan_sections(intent, model, catalog, ranking, [])
    prof = plan.by_theme(T.PROFITABILITY.value)
    assert prof is not None and prof.supported


def test_sections_in_canonical_reading_order(sales_db):
    model, catalog, ranking = _ranking(sales_db)
    intent = parse_dashboard_intent(
        "dashboard with risks, forecast, growth, revenue and customer analysis")
    plan = plan_sections(intent, model, catalog, ranking, [])
    order = ["kpi_overview", "growth_analysis", "customer_analysis", "product_analysis",
             "profitability", "inventory_health", "forecast_outlook", "risks_opportunities"]
    idx = [order.index(s.id) for s in plan.sections]
    assert idx == sorted(idx)


def test_deterministic(sales_db):
    model, catalog, ranking = _ranking(sales_db)
    intent = parse_dashboard_intent("revenue growth profitability dashboard")
    a = plan_sections(intent, model, catalog, ranking, [])
    b = plan_sections(intent, model, catalog, ranking, [])
    assert [s.model_dump() for s in a.sections] == [s.model_dump() for s in b.sections]


# ── Northwind end-to-end ──────────────────────────────────────────────────────────

def test_northwind_revenue_first_and_inventory_supported():
    import os
    if not os.path.exists("/app/data/northwind.db"):
        return
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
    model, catalog, ranking = _ranking(cfg)
    intent = parse_dashboard_intent(
        "executive dashboard for revenue growth, customer contribution, product "
        "profitability, inventory health and demand forecasting")
    kpis = plan_kpis(model, catalog, ranking, intent, limit=6)
    profiles = {p.name: p for p in ranking.profiles}
    assert profiles[kpis[0]].tier == 1                        # strategic leads
    assert all(profiles[n].role is not MetricRole.PER_UNIT for n in kpis)  # no Unit Price
    plan = plan_sections(intent, model, catalog, ranking, [])
    assert plan.by_theme(T.INVENTORY.value).supported        # Northwind has stock levels
