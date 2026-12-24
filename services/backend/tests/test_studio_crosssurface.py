"""
Cross-surface reuse tests (Phase 21, slice 4).

One session, many formats: switch between existing artifacts without regenerating, and
build the whole package (dashboard + deck + memo) from a single plan/findings — all
sharing the same focus, so the three surfaces tell the same story.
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
    db = tmp_path / "cross.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, region TEXT, segment TEXT)"))
        c.execute(text("CREATE TABLE orders (order_id INTEGER PRIMARY KEY, order_date DATE, customer_id INTEGER REFERENCES customers(customer_id), revenue REAL, cost REAL)"))
        c.execute(text("INSERT INTO customers VALUES (1,'North','SMB'),(2,'South','Ent')"))
        for i in range(1, 13):
            c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                      {"o": i, "d": f"2024-{(i % 12) + 1:02d}-15", "c": (i % 2) + 1, "r": 100.0 * i, "co": 40.0 * i})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Cross")


# ── classification ────────────────────────────────────────────────────────────────────

def test_switch_and_package_classification(biz_db):
    b = default_engine.get_bundle(biz_db)

    def act(msg, existing):
        return classify(msg, b.model, b.catalog, True, "dashboard", existing)

    assert act("show me the deck", {"dashboard", "presentation"}).kind is ActionKind.SWITCH
    assert act("go back to the dashboard", {"dashboard", "presentation"}).kind is ActionKind.SWITCH
    assert act("make the full package", {"dashboard"}).kind is ActionKind.PACKAGE
    assert act("give me a dashboard and a memo", {"dashboard"}).kind is ActionKind.PACKAGE
    # a transform is NOT a package even though it names two surfaces
    assert act("turn this dashboard into a deck", {"dashboard"}).kind is ActionKind.CHANGE_SURFACE


# ── switch: no regeneration ──────────────────────────────────────────────────────────────

def test_switch_does_not_regenerate(biz_db):
    s = create_session(biz_db)
    apply_message(s, "dashboard on revenue by region")
    dash_id = s.current_artifact().id
    apply_message(s, "now turn this into a deck")
    assert s.current_artifact().kind == "presentation"
    n_artifacts = len(s.artifacts)

    t = apply_message(s, "go back to the dashboard")
    assert t.action == "switch"
    assert len(s.artifacts) == n_artifacts          # nothing new built
    assert s.current_artifact().id == dash_id       # the original dashboard is active again


def test_switch_missing_surface_guides(biz_db):
    s = create_session(biz_db)
    apply_message(s, "dashboard on revenue")
    t = apply_message(s, "show me the memo")        # no memo exists → CHANGE_SURFACE builds one
    assert s.latest_of_kind("memo") is not None      # it built the memo rather than erroring


# ── package: three surfaces from one plan ────────────────────────────────────────────────

def test_package_builds_all_three(biz_db):
    s = create_session(biz_db)
    t = apply_message(s, "build the full package on revenue and margin by region")
    assert t.action == "package"
    kinds = {a.kind for a in s.artifacts}
    assert kinds == {"dashboard", "presentation", "memo"}
    # active lands on the dashboard (most explorable)
    assert s.current_artifact().kind == "dashboard"
    # all three share the session focus → same story
    assert "Region" in s.working_plan.focus_dimensions


def test_package_then_edit_targets_active(biz_db, monkeypatch):
    s = create_session(biz_db)
    apply_message(s, "make the complete set on revenue by region")
    # active is the dashboard; an edit should hit the dashboard, not the memo/deck
    t = apply_message(s, "remove the cost kpi")
    assert s.current_artifact().kind == "dashboard"
    assert t.artifact_id == s.current_artifact().id
