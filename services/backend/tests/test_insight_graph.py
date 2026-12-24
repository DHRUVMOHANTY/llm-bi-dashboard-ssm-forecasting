"""
Phase 31 — InsightGraph (Executive Narrative Intelligence) tests.

Pure interpretation over a synthetic bundle. Covers the acceptance cases:
  1 Revenue↑ Customers flat → monetization   2 Revenue↑ Profit↓ → margin pressure
  3 concentration driver → risk+opportunity   4 positive forecast → explained outlook
  5 flat business → honest stability, no fabricated urgency   + S8 depth audit.

Run: pytest tests/test_insight_graph.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

from driver_engine import Driver
from insight_graph import build_insight_graph
from intelligence_layer.figures import Figure, FigureRegistry
from recommendation_engine import Recommendation
from risk_engine import Risk


# ── builders ─────────────────────────────────────────────────────────────────────

def _fig(metric, delta=None, fc=None, fmt="number"):
    return Figure(id=metric.lower().replace(" ", "_"), metric=metric, value=1000.0,
                  value_format=fmt, period="YoY", delta_pct=delta, forecast_growth=fc,
                  forecast_horizon=12, forecast_grain="month")


def _registry(figs, lead="Revenue"):
    return FigureRegistry(figures={f.metric: f for f in figs}, lead_forecast_metric=lead)


_ROLES = {"Revenue": "derived_strategic", "Sales": "derived_strategic", "Profit": "derived_strategic",
          "Margin %": "ratio", "Customer Count": "count", "Order Count": "count"}


def _ranking(metrics):
    profiles = []
    for i, m in enumerate(metrics):
        profiles.append(SimpleNamespace(name=m, role=SimpleNamespace(value=_ROLES.get(m, "count")),
                                        tier=1 if m in ("Revenue", "Sales") else 2,
                                        importance_score=100 - i))
    return SimpleNamespace(profiles=profiles, profile=lambda m: next((p for p in profiles if p.name == m), None))


def _forecast(metric, growth=None, conf=0.9, label="high", hist=None):
    return SimpleNamespace(measure=metric, projected_growth_pct=growth, confidence=conf,
                           quality_label=label, historical=hist or [100.0] * 12,
                           scenario_best=1500, scenario_worst=1100, horizon=12, grain="month",
                           renderable=True, forecast=[100.0] * 12)


def _bundle(figs, *, drivers=None, risks=None, recs=None, forecasts=None, archetype="steady_state"):
    return SimpleNamespace(
        figures=_registry(figs), drivers=drivers or [], risks=risks or [],
        recommendations_v2=recs or [], forecasts=forecasts or {}, archetype_id=archetype)


# ── Case 1 — monetization ─────────────────────────────────────────────────────────

def test_case1_revenue_up_customers_flat_explains_monetization():
    b = _bundle([_fig("Revenue", delta=18.0, fc=10.0, fmt="currency"), _fig("Customer Count", delta=0.5)],
                archetype="growth_story")
    g = build_insight_graph(b, _ranking(["Revenue", "Customer Count"]))
    rel = [r for r in g.relationships if r.kind == "monetization"]
    assert rel, [r.kind for r in g.relationships]
    assert "spending more" in rel[0].implication and "Revenue" in rel[0].metrics
    # not a raw value
    assert "$" not in g.observations[0].behavior


# ── Case 2 — margin pressure ──────────────────────────────────────────────────────

def test_case2_revenue_up_profit_down_explains_margin_pressure():
    b = _bundle([_fig("Revenue", delta=15.0, fc=8.0, fmt="currency"),
                 _fig("Profit", delta=-12.0, fmt="currency")], archetype="turnaround")
    g = build_insight_graph(b, _ranking(["Revenue", "Profit"]))
    rel = [r for r in g.relationships if r.kind == "margin_sacrifice"]
    assert rel and "margin" in rel[0].implication.lower()


# ── Case 3 — concentration → risk + opportunity ──────────────────────────────────

def test_case3_concentration_surfaces_risk_and_opportunity():
    conc = Risk(title="Revenue growth concentrated in West", type="concentration", severity=0.6,
                severity_label="moderate", confidence=0.8, score=0.48, impact="A West slowdown hurts.",
                timeframe="next 12 months", metric="Revenue", driver_ref="West")
    secondary = Driver(metric="Revenue", driver_type="growth", dimension="Region",
                       dimension_value="Northeast", contribution_to_change=120.0, contribution_pct=28.0,
                       direction="positive", explanation="Northeast contributed 28% of Revenue growth.",
                       confidence=0.7, period="YoY")
    b = _bundle([_fig("Revenue", delta=20.0, fc=12.0, fmt="currency")],
                drivers=[Driver(metric="Revenue", driver_type="concentration", dimension="Region",
                                dimension_value="West", contribution_to_change=620.0, contribution_pct=62.0,
                                direction="positive", explanation="West drove 62%.", confidence=0.8,
                                period="YoY"), secondary],
                risks=[conc], archetype="growth_story")
    g = build_insight_graph(b, _ranking(["Revenue"]))
    assert any(r["type"] == "concentration" for r in g.risks)
    assert any("Northeast" in o.title for o in g.opportunities)


# ── Case 4 — positive forecast explained ─────────────────────────────────────────

def test_case4_positive_forecast_is_explained_not_dumped():
    b = _bundle([_fig("Revenue", delta=12.0, fc=14.0, fmt="currency")],
                forecasts={"Revenue": _forecast("Revenue", growth=14.0)}, archetype="growth_story")
    g = build_insight_graph(b, _ranking(["Revenue"]))
    assert g.forecasts and "projected" in g.forecasts[0]["statement"]
    sig = g.observations[0]
    assert sig.behavior and "=" not in sig.behavior          # behavior, not "Revenue = X"
    # the narrative explains forward growth
    assert any("growth" in p.lower() or "forecast" in p.lower() or "projected" in p.lower()
               for p in g.executive_narrative.paragraphs)


# ── Case 5 — flat business, honest, no fabricated urgency ────────────────────────

def test_case5_flat_business_is_honest_no_fabricated_urgency():
    b = _bundle([_fig("Revenue", delta=-0.3, fc=1.0, fmt="currency")], archetype="steady_state")
    g = build_insight_graph(b, _ranking(["Revenue"]))
    assert g.relationships == [] and g.risks == [] and g.opportunities == []
    nar = " ".join(g.executive_narrative.paragraphs).lower()
    assert "urgent" not in nar and "crisis" not in nar
    assert "stable" in g.executive_narrative.lead.lower() or "flat" in nar


# ── S5 — lead with meaning, never a KPI value ────────────────────────────────────

def test_executive_narrative_leads_with_meaning():
    b = _bundle([_fig("Revenue", delta=12.0, fc=14.0, fmt="currency")], archetype="growth_story")
    g = build_insight_graph(b, _ranking(["Revenue"]))
    lead = g.executive_narrative.lead
    assert lead and "$" not in lead and not any(ch.isdigit() for ch in lead)


# ── S8 — depth audit ──────────────────────────────────────────────────────────────

def test_depth_audit_counts_and_score():
    b = _bundle([_fig("Revenue", delta=18.0, fc=12.0, fmt="currency"), _fig("Profit", delta=-10.0)],
                drivers=[Driver(metric="Revenue", driver_type="concentration", dimension="Region",
                                dimension_value="West", contribution_to_change=620.0, contribution_pct=62.0,
                                direction="positive", explanation="West drove 62%.", confidence=0.8,
                                period="YoY")],
                risks=[Risk(title="Concentration", type="concentration", severity=0.6,
                            severity_label="moderate", confidence=0.8, score=0.48, impact="risk impact",
                            metric="Revenue")],
                recs=[Recommendation(title="Diversify", type="diversification", action="Diversify Revenue.",
                                     rationale="r", urgency="high", confidence=0.8, impact=0.6, score=0.48,
                                     metric="Revenue")],
                forecasts={"Revenue": _forecast("Revenue", growth=12.0)}, archetype="growth_story")
    g = build_insight_graph(b, _ranking(["Revenue", "Profit"]))
    d = g.depth
    assert d.total >= 4
    assert d.diagnostic_count >= 1 and d.prescriptive_count >= 1
    assert 0.0 <= d.depth_score <= 1.0 and d.depth_score > 0.0


def test_none_bundle_is_empty_graph():
    g = build_insight_graph(None)
    assert g.observations == [] and g.executive_narrative.paragraphs == []
