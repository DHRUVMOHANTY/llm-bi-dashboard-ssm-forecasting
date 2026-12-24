"""
Conversational studio session tests (Phase 21, slice 1).

Drives a multi-turn conversation deterministically: generate → refocus → change
surface → ask a question → undo. Asserts the working plan accumulates, artifacts are
produced into the registries, and classification routes each message correctly.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from runtime_query_engine import default_engine
from studio_dialogue import ActionKind, classify
from studio_session import apply_message, create_session


@pytest.fixture()
def biz_db(tmp_path):
    db = tmp_path / "studio_ses.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, region TEXT, segment TEXT)"))
        c.execute(text("""CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY, order_date DATE,
            customer_id INTEGER REFERENCES customers(customer_id),
            revenue REAL, cost REAL
        )"""))
        c.execute(text("INSERT INTO customers VALUES (1,'A','North','SMB'),(2,'B','South','Ent'),(3,'C','North','SMB')"))
        rid = 1
        for m in range(1, 9):
            for cust, rev in [(1, 100 * m), (3, 80 * m), (2, 50)]:
                c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                          {"o": rid, "d": f"2024-{m:02d}-15", "c": cust, "r": float(rev), "co": 40.0 * m})
                rid += 1
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="StudioSes")


# ── classification ──────────────────────────────────────────────────────────────────

def test_classifier_actions(biz_db):
    b = default_engine.get_bundle(biz_db)

    def k(msg, has_artifact, surface="dashboard"):
        return classify(msg, b.model, b.catalog, has_artifact, surface).kind

    assert k("build a dashboard on revenue by region", False) is ActionKind.GENERATE
    assert k("hello", False) is ActionKind.GENERATE                # first turn always generates
    assert k("what is driving revenue?", True) is ActionKind.QUESTION
    assert k("turn this into a deck", True) is ActionKind.CHANGE_SURFACE
    assert k("focus on margin", True) is ActionKind.REFOCUS
    assert k("undo", True) is ActionKind.UNDO
    assert k("forecast revenue", True) is ActionKind.FORECAST
    assert k("make it punchier", True) is ActionKind.REFINE_TEXT


# ── multi-turn conversation ───────────────────────────────────────────────────────────

def test_conversation_flow(biz_db):
    session = create_session(biz_db)
    assert "Revenue" in session.measures
    assert session.forecastable

    # turn 1 — generate a dashboard
    t1 = apply_message(session, "build a dashboard on revenue by region")
    assert t1.action == "generate"
    assert session.artifacts[-1].kind == "dashboard"
    assert session.working_plan.focus_dimensions == ["Region"]

    # turn 2 — refocus onto margin (no surface change)
    t2 = apply_message(session, "focus on margin")
    assert t2.action == "refocus"
    assert "Margin %" in session.working_plan.focus_measures
    assert session.artifacts[-1].kind == "dashboard"   # still a dashboard

    # turn 3 — change surface to a deck (carries the focus)
    t3 = apply_message(session, "now turn this into a board presentation")
    assert t3.action == "change_surface"
    assert session.working_plan.surface == "presentation"
    assert session.artifacts[-1].kind == "presentation"

    # turn 4 — ask a question (no new artifact)
    n_before = len(session.artifacts)
    t4 = apply_message(session, "what is driving revenue?")
    assert t4.action == "question"
    assert len(session.artifacts) == n_before
    assert t4.reply and len(t4.reply) > 10

    # turn 5 — undo the deck, back to the dashboard
    t5 = apply_message(session, "undo")
    assert t5.action == "undo"
    assert session.current_artifact().kind == "dashboard"


def test_first_message_on_create(biz_db):
    session = create_session(biz_db)
    turn = apply_message(session, "executive deck on revenue and margin")
    assert turn.artifact_id
    assert session.artifacts[-1].kind == "presentation"
    # working plan reflects the parsed focus
    assert "Revenue" in session.working_plan.focus_measures


def test_question_is_grounded_in_findings(biz_db):
    session = create_session(biz_db)
    apply_message(session, "dashboard on revenue by region")
    turn = apply_message(session, "which region leads revenue?")
    assert turn.action == "question"
    # the deterministic answer should mention a real segment from the findings
    assert "North" in turn.reply or "South" in turn.reply
