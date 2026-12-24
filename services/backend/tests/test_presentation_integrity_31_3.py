"""
Phase 31.3 — Presentation Integrity Repair.

No unknown/blank slides enter the deck; the audit fails incomplete slides; section dividers get a
dedicated layout and are excluded from the audit; "so what" is slide-own, never a global fallback.

Run: pytest tests/test_presentation_integrity_31_3.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

from insight_graph import (build_insight_graph, enrich_slides, presentation_quality_audit,
                           prune_slides)
from insight_graph.slide_intel import KNOWN_SLIDE_TYPES
from intelligence_layer.figures import Figure, FigureRegistry
from risk_engine import Risk


def _graph_with_concentration():
    fig = Figure(id="revenue", metric="Revenue", value=1000.0, value_format="currency", period="YoY",
                 delta_pct=20.0, forecast_growth=12.0, forecast_horizon=12, forecast_grain="month")
    conc = Risk(title="Revenue growth concentrated in West", type="concentration", severity=0.6,
                severity_label="moderate", confidence=0.8, score=0.48,
                impact="A slowdown in West would materially reduce Revenue.", timeframe="next 12 months",
                metric="Revenue", driver_ref="West")
    b = SimpleNamespace(figures=FigureRegistry(figures={"Revenue": fig}, lead_forecast_metric="Revenue"),
                        drivers=[], risks=[conc], recommendations_v2=[], forecasts={}, archetype_id="growth_story")
    ranking = SimpleNamespace(profiles=[SimpleNamespace(name="Revenue", role=SimpleNamespace(value="derived_strategic"),
                                                        tier=1, importance_score=100)],
                              profile=lambda m: SimpleNamespace(name="Revenue", role=SimpleNamespace(value="derived_strategic"),
                                                                tier=1, importance_score=100) if m == "Revenue" else None)
    return build_insight_graph(b, ranking)


# ── #1 — no unknown-type slide can enter the deck ────────────────────────────────

def test_prune_drops_unknown_type_slides():
    slides = [{"id": "h", "type": "hero", "title": "X"},
              {"id": "u", "type": "unknown", "title": "junk"},
              {"id": "z", "type": "mystery"},
              {"id": "c", "type": "chart", "computedData": {"series": [{"name": "Revenue", "data": [1]}]}}]
    out = prune_slides(slides)
    types = [s["type"] for s in out]
    assert "unknown" not in types and "mystery" not in types
    assert all(t in KNOWN_SLIDE_TYPES for t in types)


# ── #2 / #6 — blank content slides are removed ───────────────────────────────────

def test_prune_drops_blank_content_slides():
    slides = [{"id": "c1", "type": "chart", "computedData": {"series": []}},         # blank chart
              {"id": "k1", "type": "kpi", "kpis": []},                                # blank kpi
              {"id": "i1", "type": "insight", "insights": []},                        # blank insight
              {"id": "c2", "type": "chart", "computedData": {"series": [{"name": "Revenue", "data": [1, 2]}]}},
              {"id": "sec", "type": "section", "label": "Situation"}]                 # structural — kept
    out = prune_slides(slides)
    ids = [s["id"] for s in out]
    assert ids == ["c2", "sec"]            # the three blank slides removed; chart + section kept


# ── #3 / #6 — audit fails slides missing the contract, no fake 100% ──────────────

def test_audit_fails_incomplete_slide_no_fake_pass():
    g = _graph_with_concentration()
    slides = enrich_slides([
        {"id": "c1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region",
         "computedData": {"series": [{"name": "Revenue", "data": [1]}]}, "summary": "Rev by region."},
        {"id": "blank", "type": "narrative"},   # no text → no evidence/implication → must FAIL
    ], g)
    audit = presentation_quality_audit(slides)
    rows = {r["id"]: r for r in audit["slides"]}
    assert rows["c1"]["valid"] is True
    assert rows["blank"]["valid"] is False
    assert audit["quality_score"] == 0.5    # exactly one of two valid — never a fake 1.0


# ── #4 — "so what" is slide-own, never a global fallback ─────────────────────────

def test_implication_is_slide_own_not_global():
    g = _graph_with_concentration()           # only Revenue has a risk
    # A slide about an UNRELATED metric must NOT borrow Revenue's concentration implication.
    slides = enrich_slides([{"id": "c1", "type": "chart", "metric": "Freight",
                             "title": "Freight by Carrier", "summary": "freight",
                             "computedData": {"series": [{"name": "Freight", "data": [1]}]}}], g)
    impl = slides[0]["narrative"]["implication"]
    assert "West" not in impl and "concentrated" not in impl.lower()   # no global borrow


# ── #5 — section dividers excluded from the audit ────────────────────────────────

def test_section_dividers_excluded_from_audit_and_unenriched():
    g = _graph_with_concentration()
    slides = enrich_slides([
        {"id": "sec", "type": "section", "label": "Complication", "headline": "Risk is rising"},
        {"id": "c1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region",
         "computedData": {"series": [{"name": "Revenue", "data": [1]}]}, "summary": "x"},
    ], g)
    sec = next(s for s in slides if s["id"] == "sec")
    assert "narrative" not in sec                       # structural — never enriched / no footer
    audit = presentation_quality_audit(slides)
    assert audit["total_slides"] == 1                   # only the chart is graded, not the divider
    assert all(r["type"] != "section" for r in audit["slides"])


# ── concentration headline fires (regression for the _risk_view metric fix) ──────

def test_concentration_headline_fires_with_metric():
    g = _graph_with_concentration()
    slides = enrich_slides([{"id": "c1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region",
                             "computedData": {"series": [{"name": "Revenue", "data": [1]}]}, "summary": "x"}], g)
    assert "concentrat" in slides[0]["narrative"]["headline"].lower()
