"""
Phase 29B.3 — tests for the forecast-aware Recommendation Engine.

Recommendations are derived only from drivers / risks / forecasts, are forecast-aware, and are
never generic or fabricated. A flat business with no evidence yields [].
Run: pytest tests/test_recommendation_engine_v2.py -q
"""
from __future__ import annotations

from driver_engine import Driver
from intelligence_layer.figures import Figure, FigureRegistry
from recommendation_engine import Recommendation, build_recommendations
from risk_engine import Risk


# ── Synthetic intelligence builders ──────────────────────────────────────────────

def _registry(metric="Revenue", delta_pct=None, forecast_growth=None):
    fig = Figure(id=metric.lower(), metric=metric, value=1000.0, value_format="currency",
                 period="YoY", delta_pct=delta_pct, forecast_growth=forecast_growth,
                 forecast_horizon=12, forecast_grain="month")
    return FigureRegistry(figures={metric: fig}, lead_forecast_metric=metric)


def _forecast(confidence=0.9, quality=0.9, label="high", best=1500.0, worst=1100.0):
    class _F:
        pass
    f = _F()
    f.confidence = confidence
    f.forecast_quality = quality
    f.quality_label = label
    f.scenario_best = best
    f.scenario_worst = worst
    f.horizon = 12
    f.grain = "month"
    return f


def _growth_driver(value="Western Europe", pct=40.0, dim="Region", dtype="growth"):
    return Driver(metric="Revenue", driver_type=dtype, dimension=dim, dimension_value=value,
                  contribution_to_change=400.0, contribution_pct=pct, direction="positive",
                  explanation=f"{value} contributed {pct:.0f}% of Revenue growth YoY.",
                  confidence=0.8, period="YoY")


def _conc_risk(value="Western Europe", sev=0.6):
    return Risk(title=f"Revenue growth concentrated in {value}", type="concentration",
                severity=sev, severity_label="moderate", confidence=0.8, score=round(sev * 0.8, 3),
                evidence=[f"{value} contributed 62% of Revenue growth."],
                impact=f"A slowdown in {value} would materially reduce Revenue.",
                mitigation="Diversify.", timeframe="over the next 12 months",
                metric="Revenue", driver_ref=value)


def _decel_risk(sev=0.55):
    return Risk(title="Revenue growth is decelerating", type="deceleration", severity=sev,
                severity_label="moderate", confidence=0.7, score=round(sev * 0.7, 3),
                evidence=["Revenue grew 30% YoY but is projected to grow only 6%."],
                impact="Momentum is fading: the 24-point gap signals the trajectory is cooling.",
                mitigation="Investigate.", timeframe="over the next 12 months", metric="Revenue")


def _conf_risk(sev=0.5):
    return Risk(title="Revenue outlook rests on weak evidence", type="confidence", severity=sev,
                severity_label="moderate", confidence=0.7, score=round(sev * 0.7, 3),
                evidence=["Forecast confidence for Revenue is low (0.30)."],
                impact="Decisions anchored to the forecast carry elevated risk.",
                mitigation="Gather more history.", timeframe="over the next 12 months", metric="Revenue")


# ── Case 1 — growth recommendation ────────────────────────────────────────────────

def test_case1_strong_driver_positive_forecast_is_growth_recommendation():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=20.0, forecast_growth=12.0),
        drivers=[_growth_driver(pct=55.0)],
        risks=[], forecasts={"Revenue": _forecast()}, archetype="growth_story")
    growth = [r for r in recs if r.type == "growth"]
    assert growth, f"expected a growth rec, got {[r.type for r in recs]}"
    r = growth[0]
    # Forecast-aware: references outlook + confidence + scenario.
    assert "projected" in r.rationale and "next 12 months" in r.rationale
    assert r.supporting_drivers and r.supporting_forecasts
    assert r.score > 0


def test_growth_rec_pairs_diversification_caveat_when_concentrated():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=20.0, forecast_growth=12.0),
        drivers=[_growth_driver(value="Western Europe", pct=62.0, dtype="concentration")],
        risks=[_conc_risk("Western Europe")],
        forecasts={"Revenue": _forecast()}, archetype="growth_story")
    growth = next(r for r in recs if r.type == "growth")
    assert "diversif" in growth.action.lower()
    assert growth.supporting_risks


# ── Case 2 — diversification recommendation ──────────────────────────────────────

def test_case2_concentration_risk_is_diversification_recommendation():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=20.0, forecast_growth=8.0),
        drivers=[_growth_driver(value="Western Europe", pct=62.0, dtype="concentration")],
        risks=[_conc_risk("Western Europe")],
        forecasts={"Revenue": _forecast()})
    div = [r for r in recs if r.type == "diversification"]
    assert div, f"expected diversification, got {[r.type for r in recs]}"
    r = div[0]
    assert "Western Europe" in r.title
    assert r.supporting_risks and r.supporting_forecasts


# ── Case 3 — mitigation recommendation ───────────────────────────────────────────

def test_case3_forecast_deterioration_is_mitigation_recommendation():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=30.0, forecast_growth=6.0),
        drivers=[], risks=[_decel_risk()], forecasts={"Revenue": _forecast()})
    mit = [r for r in recs if r.type == "mitigation"]
    assert mit, f"expected mitigation, got {[r.type for r in recs]}"
    r = mit[0]
    assert r.urgency in ("high", "critical")
    assert r.supporting_risks and r.supporting_forecasts


def test_projected_decline_triggers_mitigation_without_explicit_risk():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=5.0, forecast_growth=-10.0),
        drivers=[], risks=[], forecasts={"Revenue": _forecast(best=900, worst=600)})
    assert any(r.type == "mitigation" for r in recs)


# ── Case 4 — flat business → [] ──────────────────────────────────────────────────

def test_case4_flat_business_no_recommendations():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=-0.3, forecast_growth=1.0),
        drivers=[], risks=[], forecasts={"Revenue": _forecast()}, archetype="steady_state")
    assert recs == []


# ── Case 5 — weak evidence → [] (no actionable driver/risk) ──────────────────────

def test_case5_weak_evidence_no_recommendations():
    # A marginal forecast, no drivers, no risks → nothing crosses the materiality bar.
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=2.0, forecast_growth=2.0),
        drivers=[], risks=[], forecasts={"Revenue": _forecast(confidence=0.4, quality=0.4)},
        archetype="steady_state")
    assert recs == []


# ── Stabilization + opportunity ──────────────────────────────────────────────────

def test_confidence_risk_is_stabilization_recommendation():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=5.0, forecast_growth=4.0),
        drivers=[], risks=[_conf_risk()],
        forecasts={"Revenue": _forecast(quality=0.3, label="low")})
    stab = [r for r in recs if r.type == "stabilization"]
    assert stab and "history" in stab[0].action.lower()


def test_secondary_driver_is_opportunity_recommendation():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=20.0, forecast_growth=10.0),
        drivers=[_growth_driver(value="A", pct=55.0), _growth_driver(value="B", pct=30.0)],
        risks=[], forecasts={"Revenue": _forecast()}, archetype="growth_story")
    opp = [r for r in recs if r.type == "opportunity"]
    assert opp and opp[0].metric == "Revenue"
    assert "B" in opp[0].title


# ── Forecast awareness + no-generic discipline ───────────────────────────────────

def test_every_recommendation_is_forecast_aware():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=20.0, forecast_growth=12.0),
        drivers=[_growth_driver(value="A", pct=55.0), _growth_driver(value="B", pct=30.0)],
        risks=[_conc_risk("A")], forecasts={"Revenue": _forecast()}, archetype="growth_story")
    assert recs
    for r in recs:
        # Each cites the forecast outlook (forecast-aware by construction).
        assert r.supporting_forecasts, f"{r.type} missing forecast support"
        assert "projected" in " ".join(r.supporting_forecasts)


def test_recommendation_fields_and_score():
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=20.0, forecast_growth=12.0),
        drivers=[_growth_driver(pct=55.0)], risks=[], forecasts={"Revenue": _forecast()},
        archetype="growth_story")
    r = recs[0]
    assert isinstance(r, Recommendation)
    for f in ("title", "type", "action", "rationale", "expected_impact", "urgency", "confidence",
              "impact", "score", "metric", "supporting_drivers", "supporting_risks",
              "supporting_forecasts"):
        assert hasattr(r, f)
    assert r.score == round(r.impact * r.confidence, 3)
    assert r.urgency in ("low", "moderate", "high", "critical")


def test_no_metric_no_recommendations():
    assert build_recommendations(figures=None, drivers=[], risks=[], forecasts={}) == []


# ── Work Item 2 — risk-driven recommendations anchor to the best-evidenced metric ────

def test_mitigation_anchors_to_the_metric_with_the_deceleration_risk_not_the_lead():
    """When the lead metric is Revenue but the deceleration risk belongs to a DIFFERENT metric
    (Customer Retention), the mitigation recommendation should name Retention, not force everything
    onto Revenue — this is what stops every section from repeating the same one or two KPIs
    (Phase 71 F012, over-focus on a single KPI in 32% of dashboards)."""
    retention_risk = Risk(title="Customer Retention growth is decelerating", type="deceleration",
                          severity=0.6, severity_label="moderate", confidence=0.75, score=0.45,
                          evidence=["Retention grew 20% YoY but is projected to grow only 4%."],
                          impact="Retention momentum is fading.", mitigation="Investigate.",
                          timeframe="over the next 12 months", metric="Customer Retention")
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=20.0, forecast_growth=12.0),
        drivers=[_growth_driver(pct=55.0)], risks=[retention_risk],
        forecasts={"Revenue": _forecast()}, archetype="growth_story")
    mit = next(r for r in recs if r.type == "mitigation")
    assert mit.metric == "Customer Retention"
    assert "Customer Retention" in mit.title


def test_single_metric_deck_is_unaffected_by_diversification():
    """A deck where every risk already belongs to the lead metric behaves byte-identically to
    before — diversification is never forced when there's nothing else to diversify to."""
    recs = build_recommendations(
        figures=_registry("Revenue", delta_pct=20.0, forecast_growth=6.0),
        drivers=[], risks=[_decel_risk()], forecasts={"Revenue": _forecast()})
    mit = next(r for r in recs if r.type == "mitigation")
    assert mit.metric == "Revenue"
