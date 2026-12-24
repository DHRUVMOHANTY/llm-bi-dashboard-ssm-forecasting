"""Widget recompute: kpi/chart/table/forecast recompute from filtered rows."""
from dashboard_runtime.filter_engine import apply_filters
from dashboard_runtime.widget_recompute import recompute_widgets
from schema_assembler.dashboard_builder import build_dashboard_skeleton


def _dash(panel_df, meta):
    return build_dashboard_skeleton(panel_df, meta, "test-ds", verbosity="detailed")


def test_recompute_returns_data_for_data_widgets(panel_df, meta):
    dash = _dash(panel_df, meta)
    out = recompute_widgets(panel_df, meta, dash["widgets"])
    kinds = {w["type"] for w in dash["widgets"] if w["id"] in out}
    assert "kpi" in kinds and "chart" in kinds


def test_kpi_value_changes_under_filter(panel_df, meta):
    dash = _dash(panel_df, meta)
    kpi_id = next(w["id"] for w in dash["widgets"] if w["type"] == "kpi")
    full = recompute_widgets(panel_df, meta, dash["widgets"])[kpi_id]["value"]
    north = apply_filters(panel_df, dash["filters"], {"region": "North"})
    filtered = recompute_widgets(north, meta, dash["widgets"])[kpi_id]["value"]
    assert filtered != full
    assert filtered < full          # one region is a subset of the total


def test_north_vs_south_differ(panel_df, meta):
    dash = _dash(panel_df, meta)
    kpi_id = next(w["id"] for w in dash["widgets"] if w["type"] == "kpi")
    n = recompute_widgets(apply_filters(panel_df, dash["filters"], {"region": "North"}), meta, dash["widgets"])[kpi_id]["value"]
    s = recompute_widgets(apply_filters(panel_df, dash["filters"], {"region": "South"}), meta, dash["widgets"])[kpi_id]["value"]
    assert n != s


def test_forecast_widget_recomputes_historical(panel_df, meta):
    dash = _dash(panel_df, meta)
    fc = [w for w in dash["widgets"] if w["type"] == "forecast"]
    if not fc:
        return  # dataset without forecast candidate — nothing to assert
    fid = fc[0]["id"]
    out = recompute_widgets(panel_df, meta, dash["widgets"])
    assert fid in out
    assert len(out[fid].get("historical", [])) > 0


def test_chart_data_has_expected_shape(panel_df, meta):
    dash = _dash(panel_df, meta)
    chart = next(w for w in dash["widgets"] if w["type"] == "chart")
    out = recompute_widgets(panel_df, meta, dash["widgets"])[chart["id"]]
    assert ("series" in out) or ("items" in out)


def test_empty_subset_does_not_crash(panel_df, meta):
    dash = _dash(panel_df, meta)
    empty = apply_filters(panel_df, dash["filters"], {"region": "Atlantis"})
    out = recompute_widgets(empty, meta, dash["widgets"])
    assert isinstance(out, dict)        # safe, no exception
