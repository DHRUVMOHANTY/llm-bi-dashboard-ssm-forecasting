"""
Time intelligence tests (Phase 22, slice 6).

Proves reusable semantic time comparisons (MoM/QoQ/YoY/YTD) computed over the runtime's
bucketed series — identical across connectors — plus role-playing dates, SQL/pandas parity,
and dialect-safe time bucketing (SQLite/Postgres/Redshift/Snowflake/BigQuery).
"""
from __future__ import annotations

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from query_planner import OrderBy, QuerySpec, SortDir, compile_select
from runtime_query_engine import default_engine
from time_intelligence import compute_time_intelligence
from time_intelligence.models import TimePeriod


def _amount(year: int, month: int) -> float:
    if year == 2023:
        return 100.0
    return 240.0 if month == 12 else 120.0          # 2024: 120/mo, Dec doubles


@pytest.fixture()
def two_year_db(tmp_path):
    """Monthly sales across 2023–2024 with two date roles (OrderDate, ShipDate)."""
    db = tmp_path / "ti.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("""CREATE TABLE sales (
            SaleID INTEGER PRIMARY KEY, OrderDate DATE, ShipDate DATE, Amount REAL)"""))
        sid = 1
        for year in (2023, 2024):
            for month in range(1, 13):
                c.execute(text("INSERT INTO sales VALUES (:i,:o,:s,:a)"),
                          {"i": sid, "o": f"{year}-{month:02d}-15",
                           "s": f"{year}-{month:02d}-20", "a": _amount(year, month)})
                sid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


def _by_period(cfg, measure="Amount", **kw):
    return {c.period: c for c in compute_time_intelligence(cfg, measure, **kw)}


def test_mom(two_year_db):
    c = _by_period(two_year_db)[TimePeriod.MOM]
    assert c.delta_pct == pytest.approx(100.0)       # Dec 240 vs Nov 120
    assert c.direction == "up"


def test_qoq(two_year_db):
    c = _by_period(two_year_db)[TimePeriod.QOQ]
    assert c.delta_pct == pytest.approx(33.33, abs=0.1)   # Q4 480 vs Q3 360


def test_yoy(two_year_db):
    c = _by_period(two_year_db)[TimePeriod.YOY]
    assert c.delta_pct == pytest.approx(30.0)         # TTM 1560 vs 1200
    assert c.direction == "up"


def test_ytd(two_year_db):
    c = _by_period(two_year_db)[TimePeriod.YTD]
    assert c.delta_pct == pytest.approx(30.0)         # 2024 YTD 1560 vs 2023 1200


def test_semantic_time_object_shape(two_year_db):
    c = _by_period(two_year_db)[TimePeriod.YOY]
    # the reusable object: metric/current/previous/delta/delta_pct/period
    assert c.metric == "Amount" and c.period is TimePeriod.YOY
    assert c.current == pytest.approx(1560.0) and c.previous == pytest.approx(1200.0)
    assert c.delta == pytest.approx(360.0)
    assert "30.0% YoY" in c.phrase()


def test_role_playing_dates(two_year_db):
    """The same metric can be analysed along different date roles."""
    model = default_engine.get_bundle(two_year_db).model
    roles = [td.name for td in model.entity("sales").time_dimensions]
    assert "Order Date" in roles and "Ship Date" in roles
    # Comparisons resolve along a non-primary role too.
    by_ship = _by_period(two_year_db, time_dim="Ship Date")
    assert by_ship[TimePeriod.YOY].delta_pct == pytest.approx(30.0)


def test_sql_pandas_parity(tmp_path):
    """Same monthly data as CSV (pandas) and SQLite (SQL) → identical YoY."""
    recs = [(f"{y}-{m:02d}-15", _amount(y, m)) for y in (2023, 2024) for m in range(1, 13)]
    df = pd.DataFrame(recs, columns=["order_date", "amount"])
    csv = tmp_path / "ti.csv"
    df.to_csv(csv, index=False)
    db = tmp_path / "ti2.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE sales (order_date DATE, amount REAL)"))
        for d, a in recs:
            c.execute(text("INSERT INTO sales VALUES (:d,:a)"), {"d": d, "a": a})
    eng.dispose()

    csv_yoy = _by_period(ConnectionConfig(kind=SourceKind.CSV, file_path=str(csv)))[TimePeriod.YOY]
    sql_yoy = _by_period(ConnectionConfig(kind=SourceKind.SQLITE, database=str(db)))[TimePeriod.YOY]
    assert csv_yoy.delta_pct == pytest.approx(sql_yoy.delta_pct)
    assert sql_yoy.delta_pct == pytest.approx(30.0)


def test_dialect_time_bucket_compilation(two_year_db):
    """The time bucket compiles to the right function per dialect (BigQuery explicit)."""
    plan = default_engine.plan_only(two_year_db, QuerySpec(
        measures=["Amount"], dimensions=["Order Date"], time_grain="month",
        order_by=[OrderBy(field="Order Date", direction=SortDir.ASC)]))
    assert "strftime" in str(compile_select(plan, "sqlite")).lower()
    assert "date_trunc" in str(compile_select(plan, "postgresql")).lower()
    assert "date_trunc" in str(compile_select(plan, "redshift")).lower()
    assert "date_trunc" in str(compile_select(plan, "snowflake")).lower()
    bq = str(compile_select(plan, "bigquery"))
    assert "date_trunc" in bq.lower() and "MONTH" in bq    # DATE_TRUNC(date, MONTH)
