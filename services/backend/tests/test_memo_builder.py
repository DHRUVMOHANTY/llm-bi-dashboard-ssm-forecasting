"""Executive memo — multi-surface output from the same cognition layer."""
from __future__ import annotations

from schema_assembler.memo_builder import build_executive_memo


def test_memo_has_full_structure(panel_df, meta):
    m = build_executive_memo(panel_df, meta, "ds1234567", verbosity="detailed")
    assert m["type"] == "memo"
    assert m["memoId"].startswith("memo-")
    assert m["title"] and m["summary"]
    assert len(m["metrics"]) >= 2
    assert all(k in m["metrics"][0] for k in ("label", "value", "format"))
    assert isinstance(m["highlights"], list)
    assert isinstance(m["recommendations"], list)


def test_memo_archetype_override(panel_df, meta):
    m = build_executive_memo(panel_df, meta, "ds1234567", archetype_override="risk_alert")
    assert m["archetype"] == "risk_alert"


def test_memo_focus_leads_metrics(panel_df, meta):
    base = build_executive_memo(panel_df, meta, "ds1234567")
    focused = build_executive_memo(panel_df, meta, "ds1234567", focus_columns=["units_sold"])
    # focus pulls the units_sold measure to the front of the metrics strip
    assert focused["metrics"][0]["label"] == "Units Sold"
    assert base["metrics"][0]["label"] != "Units Sold" or len(base["metrics"]) == 1


def test_memo_audience_and_accent_carried(panel_df, meta):
    m = build_executive_memo(panel_df, meta, "ds1234567", audience="board", accent="#e8c86d")
    assert m["audience"] == "board"
    assert m["accent"] == "#e8c86d"
    assert "Board" in m["subtitle"]
