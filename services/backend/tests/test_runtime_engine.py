"""
Runtime engine + analytics cache tests (Phase 20, slices 7–8).

Two things proven here:
  1. The cache: TTL expiry, LRU eviction, hit/miss stats, and that a second identical
     query through the engine is served from cache.
  2. Source parity: the SAME QuerySpec returns the SAME numbers whether the source is
     SQLite (SQL path) or a CSV (pandas path) — including ratio recomposition.
"""
from __future__ import annotations

import time

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from analytics_cache import AnalyticsCache, TTLCache, model_signature, query_signature
from data_connectors import ConnectionConfig, SourceKind
from query_planner import Filter, FilterOp, QuerySpec
from runtime_query_engine import RuntimeQueryEngine


# ── cache primitives ─────────────────────────────────────────────────────────────

def test_ttlcache_expiry_and_lru():
    c = TTLCache(maxsize=2, ttl_seconds=0.05)
    c.put("a", 1)
    assert c.get("a") == 1
    time.sleep(0.06)
    assert c.get("a") is None              # expired
    c.put("x", 1); c.put("y", 2); c.put("z", 3)   # evicts LRU "x"
    assert c.get("x") is None
    assert c.get("z") == 3
    assert c.stats.evictions >= 1


def test_signatures_are_stable_and_sensitive():
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database="/tmp/a.db")
    assert model_signature(cfg) == model_signature(cfg)
    other = ConnectionConfig(kind=SourceKind.SQLITE, database="/tmp/b.db")
    assert model_signature(cfg) != model_signature(other)
    s1 = query_signature("m", QuerySpec(measures=["Revenue"]))
    s2 = query_signature("m", QuerySpec(measures=["Revenue"]))
    s3 = query_signature("m", QuerySpec(measures=["Cost"]))
    assert s1 == s2 and s1 != s3


# ── fixtures: same data in SQLite and CSV ─────────────────────────────────────────

_ROWS = [
    ("2024-01-10", "North", 100.0, 60.0),
    ("2024-01-20", "North", 200.0, 80.0),
    ("2024-02-05", "South", 300.0, 150.0),
    ("2024-02-15", "South", 100.0, 90.0),
]


@pytest.fixture()
def sqlite_cfg(tmp_path):
    db = tmp_path / "rt.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE orders (order_id INTEGER PRIMARY KEY, order_date DATE, region TEXT, revenue REAL, cost REAL)"))
        for i, r in enumerate(_ROWS, 1):
            c.execute(text("INSERT INTO orders VALUES (:i,:d,:rg,:rv,:c)"),
                      {"i": i, "d": r[0], "rg": r[1], "rv": r[2], "c": r[3]})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db))


@pytest.fixture()
def csv_cfg(tmp_path):
    df = pd.DataFrame(_ROWS, columns=["order_date", "region", "revenue", "cost"])
    df["order_id"] = range(1, len(df) + 1)
    path = tmp_path / "orders.csv"
    df.to_csv(path, index=False)
    return ConnectionConfig(kind=SourceKind.CSV, file_path=str(path))


def _engine():
    return RuntimeQueryEngine(cache=AnalyticsCache(model_ttl=60, query_ttl=60))


# ── engine: caching ───────────────────────────────────────────────────────────────

def test_query_cache_hit(sqlite_cfg):
    eng = _engine()
    spec = QuerySpec(measures=["Revenue"], dimensions=["Region"])
    first = eng.run(sqlite_cfg, spec)
    assert first.cache_hit is False
    second = eng.run(sqlite_cfg, spec)
    assert second.cache_hit is True
    assert second.rows == first.rows
    assert eng.cache.query.stats.hits >= 1


# ── engine: SQL vs file parity ────────────────────────────────────────────────────

def _as_map(result, key, val):
    return {row[key]: round(row[val], 4) if row[val] is not None else None for row in result.rows}


def test_sql_and_csv_agree_on_revenue(sqlite_cfg, csv_cfg):
    eng = _engine()
    spec = QuerySpec(measures=["Revenue"], dimensions=["Region"])
    sql_res = eng.run(sqlite_cfg, spec)
    csv_res = eng.run(csv_cfg, spec)
    assert _as_map(sql_res, "Region", "Revenue") == {"North": 300.0, "South": 400.0}
    assert _as_map(csv_res, "Region", "Revenue") == _as_map(sql_res, "Region", "Revenue")


def test_sql_and_csv_agree_on_recomposed_margin(sqlite_cfg, csv_cfg):
    eng = _engine()
    spec = QuerySpec(measures=["Margin %"], dimensions=["Region"])
    sql_res = eng.run(sqlite_cfg, spec)
    csv_res = eng.run(csv_cfg, spec)
    sql_map = _as_map(sql_res, "Region", "Margin %")
    # South recomposed = 160/400 = 0.40 (NOT averaged 0.30) — on BOTH backends.
    assert sql_map["South"] == 0.4
    assert _as_map(csv_res, "Region", "Margin %") == sql_map


def test_csv_columns_have_roles_and_formats(csv_cfg):
    eng = _engine()
    res = eng.run(csv_cfg, QuerySpec(measures=["Revenue"], dimensions=["Region"]))
    roles = {c.name: c.role for c in res.columns}
    assert roles["Region"] == "dimension"
    assert roles["Revenue"] == "measure"


def test_filter_through_engine(csv_cfg):
    eng = _engine()
    spec = QuerySpec(measures=["Revenue"], dimensions=["Region"],
                     filters=[Filter(field="Region", op=FilterOp.EQ, value="South")])
    res = eng.run(csv_cfg, spec)
    assert _as_map(res, "Region", "Revenue") == {"South": 400.0}
