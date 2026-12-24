"""Filter engine: each control type + ad-hoc cross-filter + guards."""
import numpy as np
import pandas as pd

from dashboard_runtime.filter_engine import apply_filters

SPECS = [
    {"field": "date", "type": "date_range"},
    {"field": "revenue", "type": "slider"},
    {"field": "region", "type": "dropdown"},
    {"field": "city", "type": "multiselect"},
]


def _df():
    return pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=10, freq="D"),
        "region": ["North", "South"] * 5,
        "city": ["Boston", "Miami", "Boston", "Dallas", "Boston"] * 2,
        "revenue": [10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
    })


def test_empty_state_returns_all_rows():
    df = _df()
    assert len(apply_filters(df, SPECS, {})) == len(df)


def test_dropdown_equality():
    out = apply_filters(_df(), SPECS, {"region": "North"})
    assert set(out["region"]) == {"North"}
    assert len(out) == 5


def test_dropdown_all_is_noop():
    df = _df()
    assert len(apply_filters(df, SPECS, {"region": "All"})) == len(df)


def test_multiselect_membership():
    out = apply_filters(_df(), SPECS, {"city": ["Boston", "Dallas"]})
    assert set(out["city"]) <= {"Boston", "Dallas"}
    assert "Miami" not in set(out["city"])


def test_multiselect_empty_is_noop():
    df = _df()
    assert len(apply_filters(df, SPECS, {"city": []})) == len(df)


def test_date_range_between():
    out = apply_filters(_df(), SPECS, {"date": {"start": "2024-01-03", "end": "2024-01-05"}})
    assert len(out) == 3


def test_slider_numeric_range():
    out = apply_filters(_df(), SPECS, {"revenue": {"min": 40, "max": 70}})
    assert out["revenue"].min() >= 40 and out["revenue"].max() <= 70
    assert len(out) == 4


def test_list_value_on_dropdown_field_is_membership():
    # 'compare' sends a list to a DROPDOWN-typed field — must be isin, not equality.
    out = apply_filters(_df(), SPECS, {"region": ["North", "South"]})
    assert set(out["region"]) == {"North", "South"}
    assert len(out) == 10        # both regions = all rows in this fixture


def test_adhoc_field_without_spec_infers_equality():
    # cross-filter on a column that has NO filter spec → inferred dropdown equality
    out = apply_filters(_df(), [], {"region": "South"})
    assert set(out["region"]) == {"South"}


def test_unknown_column_is_ignored():
    df = _df()
    assert len(apply_filters(df, SPECS, {"not_a_column": "x"})) == len(df)


def test_none_value_is_ignored():
    df = _df()
    assert len(apply_filters(df, SPECS, {"region": None})) == len(df)


def test_combined_filters_intersect():
    out = apply_filters(_df(), SPECS, {"region": "North", "revenue": {"min": 50}})
    assert set(out["region"]) == {"North"}
    assert out["revenue"].min() >= 50


def test_nan_values_do_not_crash():
    df = _df()
    df.loc[0, "revenue"] = np.nan
    out = apply_filters(df, SPECS, {"revenue": {"min": 0}})
    assert isinstance(out, pd.DataFrame)


def test_empty_result_is_valid_frame():
    out = apply_filters(_df(), SPECS, {"region": "Atlantis"})
    assert isinstance(out, pd.DataFrame) and len(out) == 0
