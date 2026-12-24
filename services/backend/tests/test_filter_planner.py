"""
Executive filter planner tests (Phase 22.5, slice 3).

Proves the curation contract: a ranked ExecutiveFilterSet with a focused primary set + an
available secondary set; date is a primary filter; quality/drill/intent/cardinality drive
the ranking; mediocre/single-value dimensions are excluded; options are populated; and
applying a filter actually changes the numbers (semantic recompute). Connector-agnostic.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from dashboard_intelligence import parse_dashboard_intent, plan_filters
from dashboard_intelligence.filter_planner import ExecutiveFilterSet
from data_connectors import ConnectionConfig, SourceKind
from metric_intelligence import build_metric_ranking
from query_planner.models import Filter, FilterOp
from runtime_query_engine import default_engine


@pytest.fixture()
def shop_db(tmp_path):
    """Line items with a geo hierarchy (Country/Region/City), a Category, and a constant
    column (single value → should never become a filter)."""
    db = tmp_path / "shop.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE categories (CategoryID INTEGER PRIMARY KEY, CategoryName TEXT)"))
        c.execute(text("""CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY,
            Country TEXT, Region TEXT, City TEXT, Tenant TEXT)"""))
        c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY, OrderDate DATE,
            CategoryID INTEGER REFERENCES categories(CategoryID),
            CustomerID INTEGER REFERENCES customers(CustomerID),
            UnitPrice REAL, Quantity INTEGER)"""))
        c.execute(text("INSERT INTO categories VALUES (1,'Beverages'),(2,'Produce'),(3,'Dairy')"))
        countries = ["USA", "UK", "France", "Germany"]
        for i in range(1, 25):
            c.execute(text("INSERT INTO customers VALUES (:i,:co,:r,:ci,:t)"),
                      {"i": i, "co": countries[i % 4], "r": f"R{i % 6}", "ci": f"City{i}",
                       "t": "AcmeCorp"})   # Tenant constant → 1 distinct
        for i in range(1, 121):
            c.execute(text("""INSERT INTO order_lines VALUES (:l,:d,:cat,:cust,:p,:q)"""),
                      {"l": i, "d": f"2024-{1 + i % 12:02d}-15", "cat": 1 + i % 3,
                       "cust": 1 + i % 24, "p": 20.0 + i, "q": 2 + i % 6})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _plan(cfg, prompt="executive dashboard for revenue by country and category"):
    b = default_engine.get_bundle(cfg)
    ranking = build_metric_ranking(b.model, b.catalog)
    intent = parse_dashboard_intent(prompt)
    from query_dashboard.builder import _distinct_values
    head = ranking.ranked_names()[0] if ranking.profiles else None
    return plan_filters(b.model, b.catalog, ranking, intent, graph=b.graph,
                        distinct_values=lambda d: _distinct_values(cfg, d, head))


def test_returns_filter_set_with_primary_and_secondary(shop_db):
    fs = _plan(shop_db)
    assert isinstance(fs, ExecutiveFilterSet)
    assert fs.primary_filters, "expected at least one primary filter"
    assert len(fs.primary_filters) <= 5            # focused, not exhaustive


def test_date_is_a_primary_filter(shop_db):
    fs = _plan(shop_db)
    date = [f for f in fs.primary_filters if f.type == "date_range"]
    assert date, "the time dimension should be a primary date-range filter"


def test_constant_column_is_not_a_filter(shop_db):
    """Tenant has a single value → useless as a filter, must never appear."""
    fs = _plan(shop_db)
    assert all("tenant" not in f.field.lower() for f in fs.all())


def test_options_are_populated_for_categorical(shop_db):
    fs = _plan(shop_db)
    cats = [f for f in fs.all() if f.type == "multiselect"]
    assert cats and any(f.options for f in cats)   # distinct values resolved


def test_primary_filters_are_ranked_and_explained(shop_db):
    fs = _plan(shop_db)
    scores = [f.score for f in fs.primary_filters]
    assert scores == sorted(scores, reverse=True)  # ranked
    cat = [f for f in fs.primary_filters if f.type == "multiselect"]
    assert all(f.reasons for f in cat)             # provenance present


def test_intent_relevance_promotes_matching_dimension(shop_db):
    """A prompt about 'category' should make Category a primary filter."""
    fs = _plan(shop_db, "dashboard focused on category performance")
    assert any("categor" in f.field.lower() for f in fs.primary_filters)


def test_filter_actually_changes_numbers(shop_db):
    """Applying an IN filter on Country reduces Revenue (real semantic recompute)."""
    from query_dashboard.builder import build_query_dashboard
    base = build_query_dashboard(shop_db, verbosity="medium")
    rev0 = next((w["computedData"]["value"] for w in base["widgets"]
                 if w["type"] == "kpi" and w["title"] == "Revenue"), None)
    assert rev0 and rev0 > 0
    flt = [Filter(field="Country", op=FilterOp.IN, value=["USA"])]
    filt = build_query_dashboard(shop_db, verbosity="medium", filters=flt, include_filters=False)
    rev1 = next((w["computedData"]["value"] for w in filt["widgets"]
                 if w["type"] == "kpi" and w["title"] == "Revenue"), None)
    assert rev1 and rev1 < rev0                    # a single country is less than the whole


def test_deterministic(shop_db):
    a, b = _plan(shop_db), _plan(shop_db)
    assert [f.field for f in a.primary_filters] == [f.field for f in b.primary_filters]


def test_northwind_executive_filters():
    import os
    if not os.path.exists("/app/data/northwind.db"):
        return
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
    fs = _plan(cfg, "executive dashboard for revenue growth, customer contribution, "
                    "product profitability, inventory and forecasting")
    fields = [f.field.lower() for f in fs.primary_filters]
    assert any(f.type == "date_range" for f in fs.primary_filters)        # date
    assert any("country" in x or "region" in x for x in fields)           # geography
    assert any("categor" in x for x in fields)                            # category
    assert fs.secondary_filters                                           # curation: extras tucked away
