"""
Phase 36.5 — Executive Relevance Engine.

The engine must be PRINCIPLED, not a Chinook allowlist: it demotes valid-but-vanity metrics
(catalog/row counts) and technical columns on relevance signals, keeps business metrics, and
raises signal density by removing filler + duplicate charts within a slide budget.
"""
from __future__ import annotations

from executive_relevance import (
    score_kpi, score_slide, is_vanity_count, is_technical,
    filter_dashboard_kpis, is_filler, dedupe_charts, enforce_budget, curate_package,
)


# ── 36.5.1 / 36.5.2 scoring ─────────────────────────────────────────────────────────

def test_vanity_counts_demoted_business_counts_kept():
    assert is_vanity_count("Track Count") and is_vanity_count("Album Count")
    assert is_vanity_count("Record Count") and is_vanity_count("Row Count")
    assert not is_vanity_count("Customer Count") and not is_vanity_count("Order Count")
    assert score_kpi("Track Count").final_score < 0.5
    assert score_kpi("Revenue", "currency",
                     narrative_metrics={"revenue"}).final_score >= 0.5


def test_technical_kpi_scores_zero():
    assert is_technical("Milliseconds")
    assert score_kpi("Milliseconds").final_score == 0.0


def test_kpi_filter_removes_technical_and_vanity():
    schema = {"widgets": [
        {"type": "kpi", "metric": "Revenue", "format": "currency"},
        {"type": "kpi", "metric": "Customer Count", "format": "number"},
        {"type": "kpi", "metric": "Track Count", "format": "number"},
        {"type": "kpi", "metric": "Album Count", "format": "number"},
        {"type": "kpi", "metric": "Milliseconds", "format": "number"},
        {"type": "chart", "metric": "Revenue"},        # non-KPI untouched
    ]}
    res = filter_dashboard_kpis(schema, narrative_metrics={"revenue", "customer"})
    assert "Revenue" in res.kept and "Customer Count" in res.kept
    assert "Track Count" in res.removed and "Milliseconds" in res.removed
    names = [w.get("metric") for w in schema["widgets"]]
    assert "Track Count" not in names and "Milliseconds" not in names
    assert "Revenue" in names and any(w["type"] == "chart" for w in schema["widgets"])


def test_exec_card_cap():
    widgets = [{"type": "kpi", "metric": f"Metric {i}", "format": "currency"} for i in range(10)]
    schema = {"widgets": widgets}
    res = filter_dashboard_kpis(schema, max_cards=6)
    assert len(res.kept) <= 6


# ── 36.5.5 filler ───────────────────────────────────────────────────────────────────

def test_filler_detection():
    assert is_filler({"type": "section", "title": "What Is Working"})
    assert is_filler({"type": "narrative", "title": "Not everything is in decline",
                      "text": "But the full picture is more complicated."})
    assert not is_filler({"type": "chart", "title": "Revenue Analysis", "chart": {"x": 1}})
    assert not is_filler({"type": "hero", "title": "The Business Is Standing Still"})


# ── 36.5.4 chart dedup ────────────────────────────────────────────────────────────────

def test_chart_dedupe_keeps_one_per_metric_conclusion():
    slides = [
        {"type": "chart", "title": "Revenue Trend", "metric": "Revenue",
         "text": "So what — revenue relies on volume."},
        {"type": "chart", "title": "Revenue Trend Again", "metric": "Revenue",
         "text": "So what — revenue relies on volume."},          # duplicate conclusion
        {"type": "forecast", "title": "Revenue Forecast", "metric": "Revenue",
         "text": "So what — revenue will decline."},               # different conclusion → kept
    ]
    kept, removed = dedupe_charts(slides)
    titles = [s["title"] for s in kept]
    assert "Revenue Forecast" in titles
    assert len([t for t in titles if t.startswith("Revenue Trend")]) == 1
    assert removed


# ── 36.5.3 budget ─────────────────────────────────────────────────────────────────────

def test_slide_budget_protects_anchors():
    slides = ([{"type": "hero", "title": "H"}]
              + [{"type": "narrative", "title": f"N{i}"} for i in range(10)]
              + [{"type": "decision", "title": "D"}, {"type": "forecast", "title": "F"}])
    kept, removed = enforce_budget(slides, "briefing")     # cap 6
    assert len(kept) <= 6
    types = {s["type"] for s in kept}
    assert {"hero", "decision", "forecast"} <= types        # anchors survive
    assert removed


# ── 36.5.8 / 36.5.9 end-to-end ────────────────────────────────────────────────────────

def test_curate_package_raises_signal_density():
    by_kind = {
        "dashboard": {"widgets": [
            {"type": "kpi", "metric": "Revenue", "format": "currency"},
            {"type": "kpi", "metric": "Track Count", "format": "number"},
            {"type": "kpi", "metric": "Album Count", "format": "number"},
            {"type": "kpi", "metric": "Milliseconds", "format": "number"},
        ]},
        "presentation": {"slides": [
            {"type": "hero", "title": "The Business Is Standing Still"},
            {"type": "section", "title": "What This Means"},               # filler
            {"type": "chart", "title": "Revenue Trend", "metric": "Revenue",
             "text": "So what — flat.", "chart": {"x": 1}},
            {"type": "chart", "title": "Revenue Trend Again", "metric": "Revenue",
             "text": "So what — flat.", "chart": {"x": 1}},                 # dup
            {"type": "decision", "title": "Decision"},
        ]},
    }
    rep = curate_package(by_kind, narrative_metrics={"revenue", "customer"})
    assert "Track Count" in rep.removed_metrics and "Milliseconds" in rep.removed_metrics
    assert any("what this means" in s.lower() for s in rep.removed_slides)
    assert rep.removed_charts                                  # the duplicate trend
    assert rep.signal_density > 0.75                          # 36.5.9 target
    # stamped for the trust/debug output
    assert by_kind["dashboard"]["executiveRelevance"]["signalDensity"] > 0.75
    titles = [s["title"] for s in by_kind["presentation"]["slides"]]
    assert "What This Means" not in titles
