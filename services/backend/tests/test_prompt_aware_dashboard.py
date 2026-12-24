"""Prompt-aware dashboard generation — focus columns lead KPI/chart selection."""
from __future__ import annotations

from schema_assembler.dashboard_builder import build_dashboard_skeleton


def _kpis(schema) -> list[str]:
    return [w["metric"] for w in schema["widgets"] if w["type"] == "kpi"]


def test_focus_promotes_measure_to_first_kpi(panel_df, meta):
    base = build_dashboard_skeleton(panel_df, meta, "ds1234567", verbosity="detailed")
    focused = build_dashboard_skeleton(panel_df, meta, "ds1234567", verbosity="detailed",
                                       focus_columns=["units_sold"])
    assert _kpis(focused)[0] == "units_sold"
    # focus changed the ordering vs the unfocused default
    assert _kpis(focused) != _kpis(base) or _kpis(base)[0] == "units_sold"


def test_focus_is_optional_and_noop_when_empty(panel_df, meta):
    a = build_dashboard_skeleton(panel_df, meta, "ds1234567", verbosity="medium")
    b = build_dashboard_skeleton(panel_df, meta, "ds1234567", verbosity="medium", focus_columns=[])
    assert _kpis(a) == _kpis(b)


def test_unknown_focus_column_does_not_crash(panel_df, meta):
    schema = build_dashboard_skeleton(panel_df, meta, "ds1234567", verbosity="medium",
                                      focus_columns=["nonexistent_col"])
    assert any(w["type"] == "kpi" for w in schema["widgets"])
