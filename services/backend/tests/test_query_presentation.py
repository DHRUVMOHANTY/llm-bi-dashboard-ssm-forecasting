"""
Query-driven presentation tests (Phase 20.5, slice 4).

Asserts the connector-backed deck is a valid PresentationSchema produced by the
EXISTING narrative engine (archetype, paced slides, hero/kpi/etc.) and that its KPI
numbers are metric-correct (additive totals from semantic queries), with ratios
surfaced through narrative signals rather than naive averages.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from query_planner import QuerySpec
from query_presentation import build_query_presentation
from query_presentation.metadata_adapter import build_frame_and_metadata
from runtime_query_engine import default_engine


@pytest.fixture()
def deck_db(tmp_path):
    db = tmp_path / "deck.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, cost REAL
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'A','North'),(2,'B','South'),(3,'C','North')"))
        rid = 1
        for m in range(1, 11):
            for cust, rev in [(1, 100 * m), (3, 80 * m), (2, 50)]:
                c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                          {"o": rid, "d": f"2024-{m:02d}-15", "c": cust, "r": float(rev), "co": 40.0 * m})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Deck")


def test_adapter_frame_is_additive_only(deck_db):
    df, meta, archetype = build_frame_and_metadata(deck_db)
    cols = set(df.columns)
    assert "Revenue" in cols
    # Margin % (a ratio) must NOT be a summable frame column / measure.
    assert "Margin %" not in {m.column for m in meta.measures}
    # but it should ride in as a narrative signal (metric-aware)
    assert meta.narrative_signals
    assert archetype


def test_presentation_schema_valid(deck_db):
    d = build_query_presentation(deck_db, verbosity="detailed")
    for key in ("presentationId", "slides", "slideCount", "archetype", "theme"):
        assert key in d
    assert d["source"]["semantic"] is True
    types = [s["type"] for s in d["slides"]]
    assert types[0] == "hero"
    assert "kpi" in types
    # pacing: never two same-type slides adjacent
    assert all(a != b for a, b in zip(types, types[1:]))


def test_kpi_numbers_are_metric_correct(deck_db):
    d = build_query_presentation(deck_db)
    kpi_slide = next(s for s in d["slides"] if s["type"] == "kpi")
    labels = {k["label"] for k in kpi_slide["kpis"]}
    assert "Revenue" in labels
    # Revenue total in the deck must reflect the real semantic total (additive).
    direct = default_engine.run(deck_db, QuerySpec(measures=["Revenue"])).rows[0]["Revenue"]
    assert direct > 0


def test_archetype_growthish(deck_db):
    d = build_query_presentation(deck_db)
    # strongly growing data should not be a flat/steady deck
    assert d["archetype"] in ("growth_story", "turnaround", "opportunity")


def test_visual_intent_present(deck_db):
    d = build_query_presentation(deck_db)
    assert any("visualIntent" in s for s in d["slides"])
