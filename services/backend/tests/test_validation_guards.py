"""Validation guards: NaNs, empty subsets, invalid input never crash the runtime."""
import numpy as np
import pandas as pd

from dashboard_runtime.filter_engine import apply_filters
from dashboard_runtime.widget_recompute import recompute_widgets
from schema_assembler.data_computer import (
    compute_chart_data,
    compute_kpi_data,
    compute_table_data,
)


def test_kpi_on_empty_frame_returns_zero(meta):
    measure = meta.measures[0]
    empty = pd.DataFrame({c: [] for c in [measure.column]})
    res = compute_kpi_data(empty, measure, meta)
    assert res.value == 0.0


def test_kpi_handles_all_nan_column(meta):
    measure = meta.measures[0]
    df = pd.DataFrame({measure.column: [np.nan, np.nan, np.nan]})
    res = compute_kpi_data(df, measure, meta)
    assert res.value == 0.0


def test_table_on_empty_frame_is_safe(panel_df, meta):
    empty = panel_df.iloc[0:0]
    res = compute_table_data(empty, meta, max_rows=10)
    assert hasattr(res, "rows")


def test_chart_on_missing_columns_is_safe(meta):
    # a viz referencing a column that doesn't exist must not raise
    viz = meta.viz_recommendations[0]
    df = pd.DataFrame({"unrelated": [1, 2, 3]})
    res = compute_chart_data(df, viz, meta)
    assert res is not None


def test_recompute_on_empty_subset(panel_df, meta):
    from schema_assembler.dashboard_builder import build_dashboard_skeleton
    dash = build_dashboard_skeleton(panel_df, meta, "test-ds", verbosity="medium")
    empty = apply_filters(panel_df, dash["filters"], {"region": "Nowhere"})
    out = recompute_widgets(empty, meta, dash["widgets"])
    assert isinstance(out, dict)


def test_apply_filters_on_empty_frame():
    empty = pd.DataFrame({"region": pd.Series([], dtype=object)})
    out = apply_filters(empty, [{"field": "region", "type": "dropdown"}], {"region": "North"})
    assert len(out) == 0


def test_malformed_filter_value_is_ignored():
    df = pd.DataFrame({"revenue": [1, 2, 3]})
    # slider expects a dict; a stray scalar must be handled gracefully
    out = apply_filters(df, [{"field": "revenue", "type": "slider"}], {"revenue": 2})
    assert isinstance(out, pd.DataFrame)
