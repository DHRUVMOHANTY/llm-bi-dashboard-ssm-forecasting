"""
Override-layer + structural edit tests (Phase 21, slice 3).

Proves edits are override ops over a pristine base (never mutated), that add/remove
work by natural-language target, that the effective schema re-derives correctly, and
that edit-stack undo pops one op at a time.
"""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from data_connectors import ConnectionConfig, SourceKind
from studio_dialogue import ActionKind, classify
from studio_overrides import OpKind, OverrideOp, resolve_effective
from studio_session import apply_message, create_session
from runtime_query_engine import default_engine


# ── pure resolver ─────────────────────────────────────────────────────────────────────

def test_resolve_is_pure_and_non_mutating():
    base = {"title": "Base", "widgets": [{"id": "w1"}, {"id": "w2"}],
            "layouts": [{"widgetId": "w1", "y": 0, "h": 3}, {"widgetId": "w2", "y": 3, "h": 3}]}
    ops = [OverrideOp(kind=OpKind.REMOVE_WIDGET, target_id="w1"),
           OverrideOp(kind=OpKind.SET_TEXT, path="title", value="Edited")]
    eff = resolve_effective(base, "dashboard", ops)
    assert eff["title"] == "Edited"
    assert [w["id"] for w in eff["widgets"]] == ["w2"]
    # base untouched
    assert base["title"] == "Base"
    assert len(base["widgets"]) == 2


def test_add_widget_appends_with_layout():
    base = {"widgets": [{"id": "w1"}], "layouts": [{"widgetId": "w1", "y": 0, "h": 5}]}
    op = OverrideOp(kind=OpKind.ADD_WIDGET, element={"id": "new", "type": "chart"})
    eff = resolve_effective(base, "dashboard", [op])
    assert {w["id"] for w in eff["widgets"]} == {"w1", "new"}
    new_layout = next(l for l in eff["layouts"] if l["widgetId"] == "new")
    assert new_layout["y"] == 5      # placed below the existing widget


# ── classification ────────────────────────────────────────────────────────────────────

def test_element_classification(bundle_db):
    b = default_engine.get_bundle(bundle_db)

    def act(msg):
        return classify(msg, b.model, b.catalog, True, "dashboard")

    assert act("remove the cost kpi").kind is ActionKind.REMOVE_ELEMENT
    assert act("add a chart of margin by region").kind is ActionKind.ADD_ELEMENT
    a = act("add a chart of margin by region")
    assert a.element_type == "chart" and "Margin %" in a.focus_measures


# ── end-to-end conversation ─────────────────────────────────────────────────────────────

@pytest.fixture()
def bundle_db(tmp_path):
    db = tmp_path / "ovr.db"
    eng = create_engine(f"sqlite:///{db}")
    with eng.begin() as c:
        c.execute(text("CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, region TEXT, segment TEXT)"))
        c.execute(text("CREATE TABLE orders (order_id INTEGER PRIMARY KEY, order_date DATE, customer_id INTEGER REFERENCES customers(customer_id), revenue REAL, cost REAL)"))
        c.execute(text("INSERT INTO customers VALUES (1,'North','SMB'),(2,'South','Ent')"))
        for i in range(1, 13):
            c.execute(text("INSERT INTO orders VALUES (:o,:d,:c,:r,:co)"),
                      {"o": i, "d": f"2024-{(i % 12) + 1:02d}-15", "c": (i % 2) + 1, "r": 100.0 * i, "co": 40.0 * i})
    eng.dispose()
    return ConnectionConfig(kind=SourceKind.SQLITE, database=str(db), display_name="Ovr")


def test_remove_then_add_then_undo(bundle_db):
    s = create_session(bundle_db)
    apply_message(s, "dashboard on revenue and margin by region")
    art = s.current_artifact()
    base_widget_count = len(s.schemas[art.id]["widgets"])

    # remove the cost kpi (Cost is a focus measure resolvable from the model)
    t_rm = apply_message(s, "remove the cost kpi")
    assert t_rm.action == "remove_element"
    assert s.edit_count(art.id) == 1
    eff_after_rm = resolve_effective(s.schemas[art.id], "dashboard", s.overrides[art.id])
    assert len(eff_after_rm["widgets"]) < base_widget_count
    assert len(s.schemas[art.id]["widgets"]) == base_widget_count   # base untouched

    # add a chart
    t_add = apply_message(s, "add a chart of margin by segment")
    assert t_add.action == "add_element"
    assert s.edit_count(art.id) == 2
    eff = resolve_effective(s.schemas[art.id], "dashboard", s.overrides[art.id])
    assert any(w.get("xAxis") == "Segment" for w in eff["widgets"])

    # undo pops the add (edit-stack undo, not artifact-level)
    t_undo = apply_message(s, "undo")
    assert t_undo.action == "undo"
    assert s.edit_count(art.id) == 1
    assert len(s.artifacts) == 1                                     # artifact NOT removed


def test_refine_is_an_override(bundle_db, monkeypatch):
    import studio_refine.refiner as refiner
    s = create_session(bundle_db)
    apply_message(s, "dashboard on revenue by region")
    art = s.current_artifact()
    monkeypatch.setattr(refiner, "generate_prose",
                        lambda prompt, max_new_tokens=44: ("Crisp Revenue View", "flan-t5-test"))
    apply_message(s, "make the title punchier")
    # refinement is now an override op, not a base mutation
    assert any(op.kind is OpKind.SET_TEXT for op in s.overrides[art.id])
    eff = resolve_effective(s.schemas[art.id], "dashboard", s.overrides[art.id])
    assert eff["title"] == "Crisp Revenue View"
    assert s.schemas[art.id]["title"] != "Crisp Revenue View"        # base untouched
