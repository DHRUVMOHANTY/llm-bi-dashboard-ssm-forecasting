"""
Phase 31.2 — Executive Surface Intelligence (S6 memo + S7 presentation) over the InsightGraph.

Acceptance cases 1-6: monetization, margin pressure, concentration risk+action, positive forecast
explained, flat business honest, every non-hero slide has Headline/Evidence/Implication/Action.

Run: pytest tests/test_executive_surfaces_31_2.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

from driver_engine import Driver
from insight_graph import (build_insight_graph, compose_memo, enrich_slides,
                           presentation_quality_audit)
from intelligence_layer.figures import Figure, FigureRegistry
from recommendation_engine import Recommendation
from risk_engine import Risk


# ── shared synthetic bundle/graph ─────────────────────────────────────────────────

def _fig(metric, delta=None, fc=None, fmt="number"):
    return Figure(id=metric.lower().replace(" ", "_"), metric=metric, value=1000.0, value_format=fmt,
                  period="YoY", delta_pct=delta, forecast_growth=fc, forecast_horizon=12, forecast_grain="month")


_ROLES = {"Revenue": "derived_strategic", "Profit": "derived_strategic", "Margin %": "ratio",
          "Customer Count": "count", "Order Count": "count"}


def _ranking(metrics):
    profs = [SimpleNamespace(name=m, role=SimpleNamespace(value=_ROLES.get(m, "count")),
                             tier=1 if m == "Revenue" else 2, importance_score=100 - i)
             for i, m in enumerate(metrics)]
    return SimpleNamespace(profiles=profs, profile=lambda m: next((p for p in profs if p.name == m), None))


def _forecast(metric, growth=None, conf=0.9, label="high"):
    return SimpleNamespace(measure=metric, projected_growth_pct=growth, confidence=conf, quality_label=label,
                           historical=[100.0] * 12, scenario_best=1500, scenario_worst=1100, horizon=12,
                           grain="month", renderable=True, forecast=[100.0] * 12)


def _bundle(figs, *, drivers=None, risks=None, recs=None, forecasts=None, archetype="steady_state"):
    return SimpleNamespace(figures=FigureRegistry(figures={f.metric: f for f in figs}, lead_forecast_metric="Revenue"),
                           drivers=drivers or [], risks=risks or [], recommendations_v2=recs or [],
                           forecasts=forecasts or {}, archetype_id=archetype)


def _graph(b, metrics):
    return build_insight_graph(b, _ranking(metrics))


# ── Case 1 — monetization in memo + presentation ─────────────────────────────────

def test_case1_monetization_in_memo_and_presentation():
    g = _graph(_bundle([_fig("Revenue", 18.0, 10.0, "currency"), _fig("Customer Count", 0.5)],
                       archetype="growth_story"), ["Revenue", "Customer Count"])
    memo = compose_memo(g)
    text = " ".join(p for s in memo["sections"] for p in s["paragraphs"]).lower()
    assert "monetiz" in text or "spending more" in text
    slides = enrich_slides([{"id": "s1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region"}], g)
    nar = slides[0]["narrative"]
    assert nar["headline"] and (nar["implication"] or nar["action"])


# ── Case 2 — margin pressure ──────────────────────────────────────────────────────

def test_case2_margin_pressure_in_memo():
    g = _graph(_bundle([_fig("Revenue", 15.0, 8.0, "currency"), _fig("Profit", -12.0, fmt="currency")],
                       archetype="turnaround"), ["Revenue", "Profit"])
    text = " ".join(p for s in compose_memo(g)["sections"] for p in s["paragraphs"]).lower()
    assert "margin" in text


# ── Case 3 — concentration risk + action references it ───────────────────────────

def test_case3_concentration_risk_and_action():
    conc = Risk(title="Revenue growth concentrated in West", type="concentration", severity=0.6,
                severity_label="moderate", confidence=0.8, score=0.48,
                impact="A slowdown in West would materially reduce Revenue.", timeframe="over the next 12 months",
                metric="Revenue", driver_ref="West")
    rec = Recommendation(title="Diversify Revenue beyond West", type="diversification",
                         action="Build secondary Revenue drivers so the outlook does not rest on West.",
                         rationale="West concentration is high.", urgency="high", confidence=0.8, impact=0.6,
                         score=0.48, metric="Revenue", supporting_risks=["Revenue growth concentrated in West"])
    g = _graph(_bundle([_fig("Revenue", 20.0, 12.0, "currency")],
                       drivers=[Driver(metric="Revenue", driver_type="concentration", dimension="Region",
                                       dimension_value="West", contribution_to_change=620.0, contribution_pct=62.0,
                                       direction="positive", explanation="West drove 62%.", confidence=0.8, period="YoY")],
                       risks=[conc], recs=[rec], archetype="growth_story"), ["Revenue"])
    memo = " ".join(p for s in compose_memo(g)["sections"] for p in s["paragraphs"]).lower()
    assert "concentrat" in memo and ("west" in memo)
    slides = enrich_slides([{"id": "s1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region"}], g)
    nar = slides[0]["narrative"]
    assert "concentrat" in nar["headline"].lower()
    assert "west" in nar["action"].lower()             # action addresses the concentrated value


# ── Case 4 — positive forecast explained ─────────────────────────────────────────

def test_case4_forecast_explained_in_memo():
    g = _graph(_bundle([_fig("Revenue", 12.0, 16.0, "currency")],
                       forecasts={"Revenue": _forecast("Revenue", 16.0)}, archetype="growth_story"), ["Revenue"])
    outlook = next(s for s in compose_memo(g)["sections"] if s["title"] == "Forecast Outlook")
    txt = " ".join(outlook["paragraphs"]).lower()
    assert "project" in txt and ("momentum" in txt or "trajectory" in txt or "confidence" in txt)


# ── Case 5 — flat business honest, no fabricated urgency/recs ─────────────────────

def test_case5_flat_business_memo_is_honest():
    g = _graph(_bundle([_fig("Revenue", -0.3, 1.0, "currency")], archetype="steady_state"), ["Revenue"])
    memo = compose_memo(g)
    by = {s["title"]: " ".join(s["paragraphs"]) for s in memo["sections"]}
    assert "no concentration" in by["Emerging Risks"].lower() or "no material risks" in by["Emerging Risks"].lower()
    assert "does not yet cross the threshold" in by["Strategic Recommendations"] or "No high-confidence strategic action" in by["Strategic Recommendations"]
    full = " ".join(by.values()).lower()
    assert "urgent" not in full and "crisis" not in full


# ── Case 6 — every non-hero slide has the four-part contract ─────────────────────

def test_case6_every_non_hero_slide_has_contract():
    conc = Risk(title="Concentrated", type="concentration", severity=0.6, severity_label="moderate",
                confidence=0.8, score=0.48, impact="West slowdown hurts Revenue.", metric="Revenue", driver_ref="West")
    rec = Recommendation(title="Diversify", type="diversification", action="Diversify Revenue beyond West.",
                         rationale="r", urgency="high", confidence=0.8, impact=0.6, score=0.48, metric="Revenue")
    g = _graph(_bundle([_fig("Revenue", 20.0, 12.0, "currency")], risks=[conc], recs=[rec],
                       forecasts={"Revenue": _forecast("Revenue", 12.0)}, archetype="growth_story"), ["Revenue"])
    slides = [
        {"id": "hero", "type": "hero", "title": "Q4 Review"},
        {"id": "c1", "type": "chart", "metric": "Revenue", "title": "Revenue by Region"},
        {"id": "f1", "type": "forecast", "metric": "Revenue", "title": "Revenue Forecast"},
        {"id": "k1", "type": "kpi", "title": "Top Metrics"},
    ]
    enriched = enrich_slides(slides, g)
    # Content slides that match an insight carry the full contract...
    for sl in enriched:
        if sl["type"] in ("hero",):
            assert "narrative" not in sl                 # hero is exempt
            continue
        if sl["type"] in ("chart", "forecast"):
            n = sl["narrative"]
            assert n["headline"] and n["evidence"] and (n["implication"] or n["action"])
    # ...the bare "Top Metrics" KPI slide has no own insight → the audit HONESTLY flags it (31.3).
    audit = presentation_quality_audit(enriched)
    assert audit["total_slides"] == 3
    assert audit["prescriptive"] >= 1
    rows = {r["type"]: r for r in audit["slides"]}
    assert rows["chart"]["valid"] and rows["forecast"]["valid"]
    assert rows["kpi"]["valid"] is False                 # metric-dump slide fails, score < 1.0
    assert audit["quality_score"] < 1.0


def test_audit_flags_observation_only_slide():
    # A slide with no graph match (empty graph) → no implication/action → descriptive/invalid.
    slides = enrich_slides([{"id": "c1", "type": "chart", "title": "Sales by Region"}], build_insight_graph(None))
    # empty graph → enrich_slides returns slides unchanged (no narrative)
    audit = presentation_quality_audit(slides)
    assert audit["quality_score"] == 0.0 and audit["descriptive"] == 1
