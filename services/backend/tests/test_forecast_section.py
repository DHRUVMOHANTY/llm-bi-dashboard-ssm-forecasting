"""
Forecast & Outlook section tests (Phase 22.5, slice 5).

Proves: ForecastConfidence is the single source of truth; quality scoring rewards long,
stable, tight-band series and punishes short/noisy ones; the section renders forecast
chart + projected KPIs + a quality-honest narrative; low-quality forecasts are hidden;
SQL and pandas backends build the same forecast input series; Northwind forecast coverage.
"""
from __future__ import annotations

import csv
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, text

from dashboard_intelligence import (
    build_forecast_confidence,
    forecast_narrative,
    score_forecast_quality,
)
from dashboard_intelligence.forecast_confidence import ForecastConfidence
from data_connectors import ConnectionConfig, SourceKind


def _series(historical, forecast, lower=None, upper=None, model="mamba"):
    n = len(forecast)
    return SimpleNamespace(
        historical=historical, forecast=forecast,
        lower=lower or [f * 0.95 for f in forecast], upper=upper or [f * 1.05 for f in forecast],
        history_labels=[f"2023-{1 + i % 12:02d}-01" for i in range(len(historical))],
        forecast_labels=[f"2025-{1 + i % 12:02d}-01" for i in range(n)], model=model, note=None)


# ── confidence + quality (pure, no forecasting service) ────────────────────────────

def test_quality_high_for_long_stable_tight_series():
    hist = [100 + (i % 3) for i in range(24)]           # long, low volatility
    fc = [103, 104, 105]
    q = score_forecast_quality(hist, fc, [102, 103, 104], [104, 105, 106])
    assert q >= 0.62                                     # "high" band


def test_quality_zero_for_short_series():
    assert score_forecast_quality([10, 11, 12], [13], [12], [14]) == 0.0


def test_volatility_lowers_quality():
    stable = [100] * 18
    noisy = [10 if i % 2 else 200 for i in range(18)]
    fc, lo, up = [100, 100], [98, 98], [102, 102]
    assert score_forecast_quality(stable, fc, lo, up) > score_forecast_quality(noisy, fc, lo, up)


def test_build_confidence_projected_value_and_growth():
    fc = build_forecast_confidence("Revenue", "month", 3, _series([100] * 12, [110, 115, 120]))
    assert fc.projected_value == 120
    assert fc.projected_growth_pct == pytest.approx(20.0, abs=0.1)   # 100 → 120
    assert fc.renderable and fc.quality_label in ("high", "moderate")


def test_narrative_mentions_growth_and_confidence():
    fc = build_forecast_confidence("Revenue", "month", 12, _series([100] * 24, [110] * 12))
    text = forecast_narrative(fc)
    assert "Revenue is projected to grow" in text
    assert "confidence" in text.lower()


def test_low_quality_forecast_hidden():
    """A short, wildly-uncertain forecast must not be presented as confident."""
    fc = build_forecast_confidence("Revenue", "month", 2,
                                   _series([5, 80, 5, 90], [50, 50], lower=[0, 0], upper=[200, 200]))
    assert not fc.renderable
    assert fc.quality_label == "low"


def test_no_forecast_produced_is_not_renderable():
    fc = build_forecast_confidence("Revenue", "month", 12,
                                   SimpleNamespace(historical=[1, 2, 3], forecast=[], lower=[],
                                                   upper=[], history_labels=[], forecast_labels=[],
                                                   model="x", note="series too short"))
    assert not fc.renderable and fc.projected_value is None


# ── section rendering (deterministic: hand-built ForecastConfidence, no Mamba) ──────

@pytest.fixture()
def ts_db(tmp_path):
    """24 months of revenue + customers + orders → forecastable headline and counts."""
    db = tmp_path / "ts.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("""CREATE TABLE customers (CustomerID INTEGER PRIMARY KEY, Country TEXT)"""))
        c.execute(text("""CREATE TABLE order_lines (LineID INTEGER PRIMARY KEY, OrderDate DATE,
            CustomerID INTEGER REFERENCES customers(CustomerID), UnitPrice REAL, Quantity INTEGER)"""))
        for i in range(1, 21):
            c.execute(text("INSERT INTO customers VALUES (:i,:co)"),
                      {"i": i, "co": ["USA", "UK"][i % 2]})
        lid = 1
        for m in range(24):
            for k in range(10):
                c.execute(text("INSERT INTO order_lines VALUES (:l,:d,:c,:p,:q)"),
                          {"l": lid, "d": f"{2023 + m // 12}-{1 + m % 12:02d}-15",
                           "c": 1 + lid % 20, "p": 25.0 + k, "q": 3 + k % 4})
                lid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _manual_forecasts(cfg):
    """Build renderable ForecastConfidence for the section's forecast measures, deterministically."""
    from metric_intelligence import build_metric_ranking
    from query_dashboard.forecast_enrich import select_forecast_measures
    from runtime_query_engine import default_engine

    b = default_engine.get_bundle(cfg)
    ranking = build_metric_ranking(b.model, b.catalog)
    measures = select_forecast_measures(b.model, b.catalog, ranking)
    out = {}
    for m in measures:
        out[m] = build_forecast_confidence(m, "month", 12, _series([100] * 24, [110] * 12))
    return measures, out


def test_forecast_section_renders_chart_kpis_narrative(ts_db):
    from query_dashboard.builder import build_query_dashboard
    measures, forecasts = _manual_forecasts(ts_db)
    d = build_query_dashboard(ts_db, verbosity="detailed",
                              prompt="revenue and demand forecasting", forecasts=forecasts)
    assert any(s["id"] == "forecast_outlook" for s in d["sections"])
    fsec = [w for w in d["widgets"] if w.get("section") == "forecast_outlook"]
    types = {w["type"] for w in fsec}
    assert "forecast" in types                               # Forecast Chart + confidence band
    assert any(w["type"] == "kpi" and w["title"].startswith("Projected") for w in fsec)
    assert any(w["type"] == "insight" and "Outlook" in w.get("title", "") for w in fsec)
    # explainability present
    assert d["forecast"] and all("forecast_quality" in e for e in d["forecast"])
    # Phase 34 (D5): a monthly projected KPI must carry the per-period grain in its title
    # so its value is never read as an annual total ("$34.48" vs a $2.3K total).
    proj = [w for w in fsec if w["type"] == "kpi" and w["title"].startswith("Projected")]
    assert proj and all("(per month)" in w["title"] for w in proj)
    assert all(w.get("grainLabel") == "per month" for w in proj)


def test_low_quality_section_hidden(ts_db):
    from query_dashboard.builder import build_query_dashboard
    from query_dashboard.forecast_enrich import select_forecast_measures
    from metric_intelligence import build_metric_ranking
    from runtime_query_engine import default_engine
    b = default_engine.get_bundle(ts_db)
    measures = select_forecast_measures(b.model, b.catalog,
                                        build_metric_ranking(b.model, b.catalog))
    weak = {m: build_forecast_confidence(m, "month", 2,
            _series([5, 80, 5, 90], [50, 50], lower=[0, 0], upper=[200, 200])) for m in measures}
    d = build_query_dashboard(ts_db, verbosity="detailed",
                              prompt="demand forecasting", forecasts=weak)
    assert not any(s["id"] == "forecast_outlook" for s in d["sections"])   # hidden, not faked


# ── SQL / pandas parity ────────────────────────────────────────────────────────────

def test_sql_pandas_parity_of_forecast_series(tmp_path):
    """The forecast INPUT series must be identical whether built via SQL (sqlite) or
    pandas (CSV) — the connector-agnostic guarantee (independent of the Mamba service)."""
    import asyncio
    from query_dashboard.forecast_enrich import compute_forecast_confidences

    rows = [("OrderDate", "UnitPrice", "Quantity")]
    data = [(f"2023-{1 + m % 12:02d}-15", 25.0 + k, 3 + k % 4)
            for m in range(24) for k in range(8)]
    # CSV
    csv_path = tmp_path / "sales.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(rows[0])
        for r in data:
            w.writerow(r)
    # single-table sqlite with the same rows
    db = tmp_path / "sales.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE sales (OrderDate DATE, UnitPrice REAL, Quantity INTEGER)"))
        for r in data:
            c.execute(text("INSERT INTO sales VALUES (:d,:p,:q)"),
                      {"d": r[0], "p": r[1], "q": r[2]})
    eng.dispose()

    csv_cfg = ConnectionConfig(kind=SourceKind.CSV, file_path=str(csv_path))
    db_cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))

    async def _hist(cfg):
        fcs = await compute_forecast_confidences(cfg, ["Revenue"], "month", 6)
        return fcs.get("Revenue")

    csv_fc = asyncio.get_event_loop().run_until_complete(_hist(csv_cfg))
    db_fc = asyncio.get_event_loop().run_until_complete(_hist(db_cfg))
    assert csv_fc and db_fc
    assert csv_fc.historical == db_fc.historical            # identical input series
    assert csv_fc.history_points == db_fc.history_points
    assert csv_fc.renderable == db_fc.renderable


def test_northwind_forecast_coverage():
    import asyncio
    import os
    if not os.path.exists("/app/data/northwind.db"):
        return
    from query_dashboard.builder import build_query_dashboard
    from query_dashboard.forecast_enrich import forecasts_for
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/app/data/northwind.db")
    forecasts = asyncio.get_event_loop().run_until_complete(forecasts_for(cfg, "month", 12))
    if not any(f.renderable for f in forecasts.values()):
        return                                              # forecasting service unavailable
    d = build_query_dashboard(cfg, verbosity="detailed",
                              prompt="revenue growth and demand forecasting", forecasts=forecasts)
    assert any(s["id"] == "forecast_outlook" for s in d["sections"])
    assert any(w["type"] == "forecast" for w in d["widgets"])
    assert any(w.get("title", "").startswith("Projected") for w in d["widgets"])
