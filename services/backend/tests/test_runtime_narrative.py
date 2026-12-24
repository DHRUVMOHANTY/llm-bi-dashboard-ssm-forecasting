"""Runtime narrative: findings/insights/recs/summary re-derive on filtered views."""
from dashboard_runtime.filter_engine import apply_filters
from dashboard_runtime.narrative_runtime import recompute_narrative
from dashboard_runtime.runtime_findings import compute_runtime_findings
from dashboard_runtime.runtime_insights import build_runtime_insights
from schema_assembler.cognition import get_profile
from schema_assembler.dashboard_builder import build_dashboard_skeleton


def _narr(df, cols_meta, profile="detailed", total=None):
    return recompute_narrative(
        df, cols_meta, "test-ds", get_profile(profile), "Retail",
        total if total is not None else len(df),
    )


def test_narrative_block_shape(panel_df, cols_meta):
    n = _narr(panel_df, cols_meta)
    for k in ("archetype", "archetypeLabel", "summary", "insights", "recommendations", "rowCount"):
        assert k in n
    assert isinstance(n["insights"], list)
    assert isinstance(n["recommendations"], list)


def test_insight_count_respects_profile(panel_df, cols_meta):
    mn = _narr(panel_df, cols_meta, "minimal")
    dt = _narr(panel_df, cols_meta, "detailed")
    assert len(mn["insights"]) <= get_profile("minimal").insight_count
    assert len(dt["insights"]) <= get_profile("detailed").insight_count
    assert len(dt["insights"]) >= len(mn["insights"])


def test_summary_mentions_selection_scope(panel_df, cols_meta):
    # filtered to a subset → summary should note it's a partial selection
    sub = panel_df[panel_df["region"] == "North"]
    n = _narr(sub, cols_meta, total=len(panel_df))
    assert "selected" in n["summary"].lower()


def test_region_filter_changes_archetype_or_summary(panel_df, cols_meta):
    north = _narr(panel_df[panel_df["region"] == "North"], cols_meta, total=len(panel_df))
    south = _narr(panel_df[panel_df["region"] == "South"], cols_meta, total=len(panel_df))
    # the growth vs decline regions must not produce identical narratives
    assert (north["archetype"], north["summary"]) != (south["archetype"], south["summary"])


def test_sparse_subset_degrades_safely(cols_meta):
    import pandas as pd
    tiny = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=2),
        "region": ["North", "South"], "product_category": ["A", "B"],
        "revenue": [100.0, 200.0], "units_sold": [2, 4],
    })
    n = _narr(tiny, cols_meta, total=1000)
    assert n["archetype"] == "steady_state"
    assert n["insights"] == [] and n["recommendations"] == []


def test_runtime_findings_guard_on_tiny_frame(cols_meta):
    import pandas as pd
    one = pd.DataFrame({"date": ["2024-01-01"], "region": ["North"],
                        "product_category": ["A"], "revenue": [1.0], "units_sold": [1]})
    findings, arch, meta = compute_runtime_findings(one, cols_meta, "test-ds")
    assert findings == [] and arch.id == "steady_state" and meta is None


def test_build_runtime_insights_caps_at_profile(panel_df, meta):
    from schema_assembler.narrative_planner import extract_findings
    findings = extract_findings(panel_df, meta)
    items = build_runtime_insights(findings, get_profile("minimal"))
    assert len(items) <= get_profile("minimal").insight_count
    if items:
        assert {"text", "severity", "source"} <= set(items[0])
