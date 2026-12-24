"""
Connector-backed forecasting tests (Phase 20.5, slice 3).

The Mamba SSM service is mocked (no GPU in CI), so these assert the *orchestration*:
grain-aware series extraction, grouped per-segment forecasting, future-label
generation, ratio metric-awareness, graceful degradation, and forecast caching.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from connector_forecasting import forecast_semantic
from connector_forecasting.engine import _future_labels
from data_connectors import ConnectionConfig, SourceKind


@pytest.fixture()
def fc_db(tmp_path):
    db = tmp_path / "fc.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, cost REAL
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'A','North'),(2,'B','South')"))
        rid = 1
        for m in range(1, 11):  # 10 months
            for cust, rev in [(1, 100 * m), (2, 60 * m)]:
                c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                          {"o": rid, "d": f"2024-{m:02d}-15", "c": cust, "r": float(rev), "co": 40.0 * m})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="FC")


@pytest.fixture()
def mock_ssm(monkeypatch):
    calls = {"n": 0}

    async def fake_forecast(time_series, horizon, target_column, model_type="mamba"):
        calls["n"] += 1
        last = time_series[-1]
        fc = [last * (1 + 0.02 * i) for i in range(1, horizon + 1)]
        return {
            "model": "mamba_test",
            "forecast": fc,
            "confidence_lower": [v * 0.9 for v in fc],
            "confidence_upper": [v * 1.1 for v in fc],
            "horizon": horizon,
        }

    monkeypatch.setattr("orchestration.forecasting_client.forecast", fake_forecast)
    return calls


# ── unit: future labels ───────────────────────────────────────────────────────────

def test_future_labels_month():
    labels = _future_labels("2024-10-01", "month", 3)
    assert labels == ["2024-11-01", "2024-12-01", "2025-01-01"]


def test_future_labels_year():
    assert _future_labels("2020-01-01", "year", 2) == ["2021-01-01", "2022-01-01"]


# ── single-series forecast ──────────────────────────────────────────────────────────

async def test_single_series_forecast(fc_db, mock_ssm):
    res = await forecast_semantic(fc_db, "Revenue", time_grain="month", horizon=6)
    assert len(res.series) == 1
    s = res.series[0]
    assert s.label is None
    assert len(s.historical) == 10
    assert len(s.forecast) == 6
    assert len(s.forecast_labels) == 6
    assert len(s.lower) == 6 and len(s.upper) == 6
    assert s.model == "mamba_test"


# ── grouped forecast ────────────────────────────────────────────────────────────────

async def test_grouped_forecast_per_segment(fc_db, mock_ssm):
    res = await forecast_semantic(fc_db, "Revenue", group_by="Region",
                                  time_grain="month", horizon=4)
    labels = {s.label for s in res.series}
    assert labels == {"North", "South"}
    for s in res.series:
        assert len(s.forecast) == 4
        assert s.model == "mamba_test"
    # North (100*m) totals more than South (60*m) → ranked first.
    assert res.series[0].label == "North"


# ── metric-awareness ────────────────────────────────────────────────────────────────

async def test_ratio_measure_is_flagged(fc_db, mock_ssm):
    res = await forecast_semantic(fc_db, "Margin %", time_grain="month", horizon=3)
    assert any("ratio" in w.lower() for w in res.warnings)
    # still attempts a forecast on the recomposed series
    assert res.series and len(res.series[0].forecast) == 3


# ── caching ─────────────────────────────────────────────────────────────────────────

async def test_forecast_is_cached(fc_db, mock_ssm):
    first = await forecast_semantic(fc_db, "Revenue", horizon=5)
    assert first.cache_hit is False
    n_after_first = mock_ssm["n"]
    second = await forecast_semantic(fc_db, "Revenue", horizon=5)
    assert second.cache_hit is True
    assert mock_ssm["n"] == n_after_first   # SSM not called again


# ── graceful degradation ────────────────────────────────────────────────────────────

async def test_no_time_dimension_warns(tmp_path, mock_ssm):
    db = tmp_path / "flat.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE products (product_id INTEGER PRIMARY KEY, name TEXT, price REAL)"))
        c.execute(text("INSERT INTO products VALUES (1,'A',10.0),(2,'B',20.0)"))
    eng.dispose()
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))
    res = await forecast_semantic(cfg, "Price")
    assert any("time dimension" in w for w in res.warnings)
    assert res.series == []
