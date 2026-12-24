"""
Grounded refinement tests (Phase 21, slice 2).

The transformer is mocked (no GPU in CI). The decisive tests are the guardrails: the
number guard rejects invented figures, and a refinement updates the artifact's prose
slot in place (and re-persists) while structure/numbers are untouched.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from studio_refine import refine_current, validate_refinement
import studio_refine.refiner as refiner
from studio_overrides import resolve_effective
from studio_session import apply_message, create_session


def _effective_title(session, art):
    return resolve_effective(session.schemas[art.id], art.kind, session.overrides.get(art.id, []))["title"]


# ── validation gate ──────────────────────────────────────────────────────────────────

def test_number_guard_rejects_invented_figures():
    original = "Revenue Analytics"
    facts = "Metrics: Revenue, Margin %. Revenue up 146%"
    # an invented figure not present in original or facts → rejected
    assert validate_refinement("Revenue soars 500% this quarter", original, facts) is None
    # a figure that IS in the facts → allowed
    assert validate_refinement("Revenue up 146% — the headline", original, facts) is not None


def test_validation_shape_and_column_echo():
    facts = "Metrics: Revenue"
    assert validate_refinement("", "X", facts) is None
    assert validate_refinement("ok", "X", facts) is None                  # too short
    assert validate_refinement("a " * 40, "X", facts) is None             # too long
    assert validate_refinement("profit_margin pct trend", "X", facts) is None  # column echo
    cleaned = validate_refinement('  "Sharper Revenue Story"  ', "X", facts)
    assert cleaned == "Sharper Revenue Story"                             # quotes stripped


# ── refiner end-to-end (transformer mocked) ──────────────────────────────────────────

@pytest.fixture()
def session(tmp_path):
    db = tmp_path / "refine.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, region TEXT)"))
        c.execute(text("CREATE TABLE orders (order_id INTEGER PRIMARY KEY, order_date DATE, customer_id INTEGER REFERENCES customers(customer_id), revenue REAL, cost REAL)"))
        c.execute(text("INSERT INTO customers VALUES (1,'North'),(2,'South')"))
        for i in range(1, 13):
            c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                      {"o": i, "d": f"2024-{(i % 12) + 1:02d}-15", "c": (i % 2) + 1, "r": 100.0 * i, "co": 40.0 * i})
    eng.dispose()
    cfg = ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Refine")
    s = create_session(cfg)
    apply_message(s, "dashboard on revenue by region")
    return s


def test_refine_updates_title(session, monkeypatch):
    art = session.current_artifact()
    original_title = session.schemas[art.id]["title"]

    monkeypatch.setattr(refiner, "generate_prose",
                        lambda prompt, max_new_tokens=44: ("Sharper Revenue Story", "flan-t5-test"))
    res = refine_current(session, art, "make the title punchier")
    assert res.ok
    assert any(d.slot == "title" for d in res.diffs)
    # the effective schema shows the new title; the base is NOT mutated (override layer)
    assert _effective_title(session, art) == "Sharper Revenue Story"
    assert session.schemas[art.id]["title"] == original_title


def test_refine_rejects_hallucinated_number(session, monkeypatch):
    art = session.current_artifact()
    original_title = session.schemas[art.id]["title"]
    # model tries to invent a figure → guard rejects → no override added
    monkeypatch.setattr(refiner, "generate_prose",
                        lambda prompt, max_new_tokens=44: ("Revenue explodes 999% overnight", "flan-t5-test"))
    res = refine_current(session, art, "make it punchier")
    assert res.ok is False
    assert _effective_title(session, art) == original_title            # unchanged


def test_refine_offline_keeps_original(session, monkeypatch):
    art = session.current_artifact()
    original_title = session.schemas[art.id]["title"]
    monkeypatch.setattr(refiner, "generate_prose", lambda prompt, max_new_tokens=44: None)
    res = refine_current(session, art, "punchier")
    assert res.ok is False
    assert _effective_title(session, art) == original_title


def test_refine_through_conversation(session, monkeypatch):
    monkeypatch.setattr(refiner, "generate_prose",
                        lambda prompt, max_new_tokens=44: ("Revenue, Sharpened", "flan-t5-test"))
    turn = apply_message(session, "make the title punchier")
    assert turn.action == "refine_text"
    assert "Reworded" in turn.reply
