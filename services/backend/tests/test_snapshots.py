"""
Structural snapshots — pin the SHAPE of generated artifacts, not float values.

These guard the contract (widget/slide types, ids, ordering, filter specs, archetype)
so a refactor that silently drops a slide type or filter is caught, without being
brittle to data-dependent numbers.
"""
from schema_assembler.dashboard_builder import build_dashboard_skeleton
from schema_assembler.presentation_builder import build_presentation_skeleton
from schema_assembler.cognition import get_profile

_VALID_ARCHETYPES = {"growth_story", "risk_alert", "turnaround", "opportunity", "steady_state"}
_VALID_SLIDE_TYPES = {
    "hero", "narrative", "stat", "kpi", "chart", "forecast", "insight",
    "recommendation", "summary",
}


# ── Dashboard structural snapshot ────────────────────────────────────────────────

def test_dashboard_structure(panel_df, meta):
    dash = build_dashboard_skeleton(panel_df, meta, "test-ds", verbosity="detailed")

    assert dash["dashboardId"] == "gen-test-ds-detailed"
    assert dash["datasetId"] == "test-ds"
    assert dash["density"] == "compact"

    types = {w["type"] for w in dash["widgets"]}
    assert {"kpi", "chart", "insight", "table"} <= types

    filter_kinds = {(f["field"], f["type"]) for f in dash["filters"]}
    # the panel dataset must surface every control family
    kinds = {t for _, t in filter_kinds}
    assert {"date_range", "slider", "dropdown"} <= kinds

    # every layout entry references a real widget or a section divider
    widget_ids = {w["id"] for w in dash["widgets"]}
    for l in dash["layouts"]:
        assert l["widgetId"].startswith("__section_") or l["widgetId"] in widget_ids


def test_dashboard_detail_levels_differ(panel_df, meta):
    mn = build_dashboard_skeleton(panel_df, meta, "ds", verbosity="minimal")
    dt = build_dashboard_skeleton(panel_df, meta, "ds", verbosity="detailed")
    n_charts = lambda d: sum(1 for w in d["widgets"] if w["type"] == "chart")
    assert n_charts(mn) < n_charts(dt)
    assert mn["density"] != dt["density"]


# ── Presentation structural snapshot ─────────────────────────────────────────────

def test_presentation_structure(panel_df, meta):
    pres = build_presentation_skeleton(panel_df, meta, "test-ds", verbosity="detailed")

    # Phase 30.6: id carries a uniqueness hash (readable prefix + hash + level) so same-named
    # datasets never collide; assert the stable, route-safe shape.
    assert pres["presentationId"].startswith("pres-test-ds-")
    assert pres["presentationId"].endswith("-detailed")
    assert "/" not in pres["presentationId"] and " " not in pres["presentationId"]
    assert pres["archetype"] in _VALID_ARCHETYPES
    assert pres["slideCount"] == len(pres["slides"])

    types = [s["type"] for s in pres["slides"]]
    assert types[0] == "hero"
    assert set(types) <= _VALID_SLIDE_TYPES
    # pacing contract: no two consecutive same-type slides
    assert all(a != b for a, b in zip(types, types[1:])), types
    # ids unique
    ids = [s["id"] for s in pres["slides"]]
    assert len(ids) == len(set(ids))


def test_presentation_detail_levels_differ(panel_df, meta):
    mn = build_presentation_skeleton(panel_df, meta, "ds", verbosity="minimal")
    dt = build_presentation_skeleton(panel_df, meta, "ds", verbosity="detailed")
    assert mn["slideCount"] < dt["slideCount"]


# ── Cognition golden snapshot ────────────────────────────────────────────────────

def test_cognition_golden():
    golden = {
        "minimal":  {"kpi": 3, "charts": 1, "insights": 1, "table": False, "density": "spacious"},
        "medium":   {"kpi": 4, "charts": 3, "insights": 3, "table": True,  "density": "standard"},
        "detailed": {"kpi": 6, "charts": 4, "insights": 6, "table": True,  "density": "compact"},
    }
    for level, g in golden.items():
        p = get_profile(level)
        assert (p.kpi_count, p.chart_count, p.insight_count, p.include_table, p.density) == \
               (g["kpi"], g["charts"], g["insights"], g["table"], g["density"]), level
