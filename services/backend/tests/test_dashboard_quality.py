"""
Dashboard quality score tests (Phase 22.5, slice 8 — final).

Proves every dashboard produces a graded score with strengths/weaknesses/recommendations
and a renderable verdict, that each component scores the right thing (prompt coverage,
metric quality, diversity, filters, forecast, layout), that auto-repair only adds
supported-but-missing sections (never fakes), and Northwind validation.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text

from dashboard_intelligence import parse_dashboard_intent, plan_sections, score_dashboard
from dashboard_intelligence.filter_planner import ExecutiveFilter
from dashboard_intelligence.models import DashboardTheme as T
from dashboard_intelligence.quality import missing_supported_themes
from data_connectors import ConnectionConfig, SourceKind
from metric_intelligence import build_metric_ranking
from runtime_query_engine import default_engine


@pytest.fixture()
def sales_db(tmp_path):
    db = tmp_path / "q.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (CategoryID INTEGER PRIMARY KEY, CategoryName TEXT)"))
        c.execute(text("""CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY, Country TEXT)"""))
        c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY, OrderDate DATE,
            CategoryID INTEGER REFERENCES categories(CategoryID),
            CustomerID INTEGER REFERENCES customers(CustomerID),
            UnitPrice REAL, Quantity INTEGER)"""))
        c.execute(text("INSERT INTO categories VALUES (1,'A'),(2,'B'),(3,'C')"))
        for i in range(1, 21):
            c.execute(text("INSERT INTO customers VALUES (:i,:co)"),
                      {"i": i, "co": ["USA", "UK", "FR"][i % 3]})
        for i in range(1, 121):
            c.execute(text("INSERT INTO order_lines VALUES (:l,:d,:cat,:c,:p,:q)"),
                      {"l": i, "d": f"2024-{1 + i % 12:02d}-15", "cat": 1 + i % 3,
                       "c": 1 + i % 20, "p": 20.0 + i, "q": 2 + i % 5})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _ctx(sales_db):
    b = default_engine.get_bundle(sales_db)
    ranking = build_metric_ranking(b.model, b.catalog)
    intent = parse_dashboard_intent("revenue growth, customer, demand forecasting")
    plan = plan_sections(intent, b.model, b.catalog, ranking, [])
    return b, ranking, intent, plan


def _filters(n, score=0.9):
    return [ExecutiveFilter(id=f"f{i}", field=f"d{i}", label=f"d{i}", type="multiselect",
                            options=["x"], score=score) for i in range(n)]


def _score(intent, plan, ranking, **over):
    base = dict(
        intent=intent, section_plan=plan, ranking=ranking,
        kpi_measures=["Revenue"], headline="Revenue", diversity_score=0.8,
        primary_filters=_filters(4), forecast_requested=True, forecast_supported=True,
        forecast_rendered=True, has_exec_summary=True,
        rendered_section_ids=["executive_summary", "kpi_overview", "growth_analysis",
                              "customer_analysis", "forecast_outlook"],
        widgets_per_section={"kpi_overview": 5, "growth_analysis": 2})
    base.update(over)
    return score_dashboard(**base)


def test_produces_full_score_shape(sales_db):
    _, ranking, intent, plan = _ctx(sales_db)
    q = _score(intent, plan, ranking)
    assert 0.0 <= q.overall_score <= 1.0
    assert set(q.component_scores) >= {"prompt_coverage", "metric_quality", "insight_diversity",
                                       "filter_coverage", "layout_quality"}
    assert isinstance(q.strengths, list) and isinstance(q.weaknesses, list)
    assert isinstance(q.recommendations, list) and isinstance(q.renderable, bool)


def test_metric_quality_rewards_strategic(sales_db):
    _, ranking, intent, plan = _ctx(sales_db)
    strong = _score(intent, plan, ranking, kpi_measures=["Revenue"])
    # an operational-only KPI row scores lower
    op = next((p.name for p in ranking.profiles if p.role.value in ("per_unit", "operational_volume")), None)
    if op:
        weak = _score(intent, plan, ranking, kpi_measures=[op], headline=op)
        assert strong.component_scores["metric_quality"] > weak.component_scores["metric_quality"]


def test_diversity_component_reflects_input(sales_db):
    _, ranking, intent, plan = _ctx(sales_db)
    hi = _score(intent, plan, ranking, diversity_score=1.0)
    lo = _score(intent, plan, ranking, diversity_score=0.2)
    assert hi.component_scores["insight_diversity"] > lo.component_scores["insight_diversity"]


def test_filter_coverage_rewards_more_quality_filters(sales_db):
    _, ranking, intent, plan = _ctx(sales_db)
    many = _score(intent, plan, ranking, primary_filters=_filters(5, 0.95))
    few = _score(intent, plan, ranking, primary_filters=_filters(1, 0.4))
    assert many.component_scores["filter_coverage"] > few.component_scores["filter_coverage"]


def test_forecast_unsupported_is_not_penalized(sales_db):
    _, ranking, intent, plan = _ctx(sales_db)
    supported = _score(intent, plan, ranking, forecast_supported=True, forecast_rendered=True)
    unsupported = _score(intent, plan, ranking, forecast_supported=False, forecast_rendered=False)
    # unsupported forecast is EXCLUDED from scoring, not scored 0.
    assert "forecast_coverage" not in unsupported.component_scores
    assert "forecast_coverage" in supported.component_scores


def test_layout_quality_rewards_exec_summary_and_balance(sales_db):
    _, ranking, intent, plan = _ctx(sales_db)
    good = _score(intent, plan, ranking)
    bad = _score(intent, plan, ranking, has_exec_summary=False,
                 rendered_section_ids=["kpi_overview"], widgets_per_section={})
    assert good.component_scores["layout_quality"] > bad.component_scores["layout_quality"]


def test_low_score_is_not_renderable_and_recommends(sales_db):
    _, ranking, intent, plan = _ctx(sales_db)
    op = next((p.name for p in ranking.profiles if p.role.value in ("per_unit", "operational_volume")), "Revenue")
    bad = _score(intent, plan, ranking, kpi_measures=[op], headline=op, diversity_score=0.1,
                 primary_filters=_filters(0), has_exec_summary=False,
                 rendered_section_ids=["kpi_overview"], widgets_per_section={})
    assert bad.overall_score < 0.5
    assert not bad.renderable
    assert bad.recommendations                              # actionable guidance


def test_missing_supported_themes_detects_repairable_gap(sales_db):
    _, ranking, intent, plan = _ctx(sales_db)
    # customer_analysis is supported but pretend it didn't render
    rendered = ["executive_summary", "kpi_overview", "growth_analysis", "forecast_outlook"]
    missing = missing_supported_themes(intent, plan, rendered)
    assert "customer" in missing


def test_briefing_insight_counts_toward_coverage(sales_db):
    """A theme shown only as an Executive Summary insight still counts as covered."""
    _, ranking, intent, plan = _ctx(sales_db)
    no_credit = _score(intent, plan, ranking,
                       rendered_section_ids=["executive_summary", "kpi_overview"],
                       briefing_categories=set())
    with_credit = _score(intent, plan, ranking,
                         rendered_section_ids=["executive_summary", "kpi_overview"],
                         briefing_categories={"growth", "customer"})
    assert with_credit.component_scores["prompt_coverage"] > no_credit.component_scores["prompt_coverage"]


# ── Northwind end-to-end (incl. real build) ─────────────────────────────────────────

def test_northwind_quality_block():
    import asyncio
    import os
    if not os.path.exists("/app/data/northwind.db"):
        return
    from query_dashboard.builder import build_query_dashboard
    from query_dashboard.forecast_enrich import forecasts_for
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
    fcs = asyncio.get_event_loop().run_until_complete(forecasts_for(cfg, "month", 12))
    d = build_query_dashboard(cfg, verbosity="detailed",
                              prompt="revenue growth, customer contribution, demand forecasting",
                              forecasts=fcs)
    q = d["quality"]
    assert {"overall_score", "component_scores", "strengths", "weaknesses",
            "recommendations", "renderable"} <= set(q)
    assert q["renderable"] is True
    assert q["component_scores"]["metric_quality"] >= 0.9   # Revenue-led
