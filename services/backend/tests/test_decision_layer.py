"""
Phase 29B.4 — tests for Decision-First Consumption.

The decision layer RENDERS existing intelligence; it never fabricates. A flat business yields
honest empty states + a fallback. Run: pytest tests/test_decision_layer.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

from decision_layer import build_decision_layer, decision_layer_block
from driver_engine import Driver
from intelligence_layer.figures import Figure, FigureRegistry
from recommendation_engine import Recommendation
from risk_engine import Risk


# ── Bundle builder ───────────────────────────────────────────────────────────────

def _forecast(growth_label="high", best=1500.0, worst=1100.0, conf=0.9):
    return SimpleNamespace(quality_label=growth_label, scenario_best=best, scenario_worst=worst,
                           confidence=conf, grain="month", horizon=12)


def _registry(metric="Revenue", delta_pct=24.0, forecast_growth=14.0):
    fig = Figure(id=metric.lower(), metric=metric, value=1_000_000.0, value_format="currency",
                 period="YoY", delta_pct=delta_pct, forecast_growth=forecast_growth,
                 forecast_horizon=12, forecast_grain="month")
    return FigureRegistry(figures={metric: fig}, lead_forecast_metric=metric)


def _bundle(*, drivers=None, risks=None, recs=None, figures=None, forecasts=None,
            archetype="growth_story"):
    return SimpleNamespace(
        drivers=drivers or [], risks=risks or [], recommendations_v2=recs or [],
        figures=figures, forecasts=forecasts or {}, archetype_id=archetype)


def _driver(value="Western Europe", pct=62.0, dtype="concentration"):
    return Driver(metric="Revenue", driver_type=dtype, dimension="Region", dimension_value=value,
                  contribution_to_change=620.0, contribution_pct=pct, direction="positive",
                  explanation=f"Revenue growth is concentrated — {value} alone drove {pct:.0f}% "
                  f"of the change YoY.", confidence=0.82, period="YoY")


def _risk():
    return Risk(title="Revenue growth concentrated in Western Europe", type="concentration",
                severity=0.6, severity_label="moderate", confidence=0.8, score=0.48,
                evidence=["Western Europe contributed 62% of Revenue growth."],
                impact="A slowdown in Western Europe would materially reduce Revenue.",
                mitigation="Diversify.", timeframe="over the next 12 months",
                metric="Revenue", driver_ref="Western Europe")


def _rec():
    return Recommendation(title="Accelerate Revenue growth through Western Europe", type="growth",
                          action="Increase investment in Western Europe.", rationale="…projected…",
                          expected_impact="…", urgency="high", confidence=0.85, impact=0.7,
                          score=0.6, metric="Revenue", supporting_forecasts=["Revenue is projected…"])


# ── Case 1 — strong dataset: decisions before KPIs ───────────────────────────────

def test_case1_strong_dataset_surfaces_drivers_risks_recommendations():
    b = _bundle(drivers=[_driver()], risks=[_risk()], recs=[_rec()],
                figures=_registry(), forecasts={"Revenue": _forecast()})
    block = decision_layer_block(b)
    assert block["order"] == ["briefing", "drivers", "risks", "recommendations", "forecast"]
    assert block["drivers"] and block["risks"] and block["recommendations"]
    assert block["fallback"] is None
    # Driver card carries contribution + confidence + evidence (not a generic insight).
    d = block["drivers"][0]
    assert d["contributionPct"] == 62.0 and d["confidence"] and "62%" in d["evidence"]
    # Forecast leads with the implication, not "Forecast Value = 14%".
    assert block["forecastOutlook"]["statement"].startswith("Revenue is projected to grow 14%")
    # Briefing: ≤5 takeaways, each a conclusion.
    bf = block["briefing"]
    assert 1 <= len(bf["keyTakeaways"]) <= 5 and bf["confidence"] > 0


def test_drivers_ordered_highest_impact_first():
    small = _driver(value="USA", pct=20.0, dtype="growth")
    big = _driver(value="Western Europe", pct=62.0, dtype="concentration")
    b = _bundle(drivers=[small, big], figures=_registry(), forecasts={"Revenue": _forecast()})
    block = decision_layer_block(b)
    assert block["drivers"][0]["dimensionValue"] == "Western Europe"


# ── Case 2 — flat dataset: honest empty states + fallback ────────────────────────

def test_case2_flat_dataset_shows_no_material_messages_not_fabrications():
    b = _bundle(drivers=[], risks=[], recs=[], figures=_registry(delta_pct=-0.3, forecast_growth=1.0),
                forecasts={"Revenue": _forecast()}, archetype="steady_state")
    block = decision_layer_block(b)
    assert block["drivers"] == [] and block["risks"] == [] and block["recommendations"] == []
    assert block["fallback"] == ("Business performance is stable with no material drivers, risks, "
                                 "or actions identified.")
    assert block["emptyMessages"]["drivers"] == "No material drivers identified."
    assert block["emptyMessages"]["risks"] == "No material risks identified."
    assert block["emptyMessages"]["recommendations"] == "No high-confidence strategic actions identified."
    # Briefing does not invent content.
    assert block["briefing"]["keyTakeaways"] == [block["fallback"]]


def test_risks_empty_but_drivers_present_no_global_fallback():
    b = _bundle(drivers=[_driver()], risks=[], recs=[_rec()],
                figures=_registry(), forecasts={"Revenue": _forecast()})
    block = decision_layer_block(b)
    assert block["fallback"] is None              # something material exists
    assert block["risks"] == []                    # ...but risks are honestly empty
    assert block["emptyMessages"]["risks"] == "No material risks identified."


# ── Forecast outlook ──────────────────────────────────────────────────────────────

def test_forecast_outlook_leads_with_implication_and_scenarios():
    b = _bundle(drivers=[_driver()], figures=_registry(forecast_growth=14.0),
                forecasts={"Revenue": _forecast(best=1500, worst=1100)})
    out = decision_layer_block(b)["forecastOutlook"]
    assert "projected to grow 14% over the next 12 months" in out["statement"]
    assert out["scenarioRange"]["best"] == 1500 and out["scenarioRange"]["worst"] == 1100
    assert out["confidenceLabel"] == "high"


def test_no_forecast_growth_no_outlook():
    b = _bundle(drivers=[_driver()], figures=_registry(forecast_growth=None), forecasts={})
    assert decision_layer_block(b)["forecastOutlook"] is None


# ── Briefing discipline ───────────────────────────────────────────────────────────

def test_briefing_max_five_takeaways():
    drivers = [_driver(value=f"R{i}", pct=30.0 - i, dtype="growth") for i in range(6)]
    b = _bundle(drivers=drivers, risks=[_risk()], recs=[_rec()],
                figures=_registry(), forecasts={"Revenue": _forecast()})
    bf = decision_layer_block(b)["briefing"]
    assert len(bf["keyTakeaways"]) <= 5


def test_none_bundle_is_fallback():
    block = decision_layer_block(None)
    assert block["fallback"] and block["drivers"] == []


# ── Work Item 5 — cross-block narrative dedup ────────────────────────────────────

def test_near_duplicate_recommendation_rationale_is_suppressed():
    """A recommendation whose rationale restates a driver's evidence almost verbatim should be
    rewritten to cross-reference it, not repeat it — every section must add a NEW insight
    (Phase 71 F004, duplicated reasoning in 33% of dashboards)."""
    driver = Driver(metric="Revenue", driver_type="concentration", dimension="Region",
                    dimension_value="Western Europe", contribution_to_change=620.0,
                    contribution_pct=62.0, direction="positive",
                    explanation="Revenue growth is concentrated in Western Europe, which drove "
                    "62% of the change year over year.", confidence=0.82, period="YoY")
    rec = Recommendation(title="Double down on Western Europe", type="growth",
                         action="Invest more.",
                         rationale="Revenue growth is concentrated in Western Europe, which drove "
                         "62% of the change year over year.",
                         expected_impact="…", urgency="high", confidence=0.85, impact=0.7,
                         score=0.9, metric="Revenue")
    b = _bundle(drivers=[driver], recs=[rec], figures=_registry(), forecasts={"Revenue": _forecast()})
    block = decision_layer_block(b)
    rationale = block["recommendations"][0]["rationale"]
    assert "62%" not in rationale
    assert "already covered" in rationale


def test_distinct_narrative_blocks_are_untouched():
    """Genuinely different evidence across driver/risk/recommendation must survive unchanged."""
    b = _bundle(drivers=[_driver()], risks=[_risk()], recs=[_rec()],
                figures=_registry(), forecasts={"Revenue": _forecast()})
    block = decision_layer_block(b)
    assert "62%" in block["drivers"][0]["evidence"]
    assert "materially reduce" in block["risks"][0]["impact"]


# ── RFC-001: metric override (Rendering Coherence Audit, Repair Priority Item 1) ──────────────

def _dual_registry():
    """Two figures — 'Revenue' (the pre-RFC-001 registry.lead_forecast_metric default) and
    'Revenue Growth' (a stand-in for a canonical ca.metric that diverges from it)."""
    old = Figure(id="revenue", metric="Revenue", value=1_000_000.0, value_format="currency",
                period="YoY", delta_pct=10.0, forecast_growth=8.0, forecast_horizon=12,
                forecast_grain="month")
    new = Figure(id="revenue_growth", metric="Revenue Growth", value=0.08, value_format="percent",
                period="YoY", delta_pct=2.0, forecast_growth=-5.0, forecast_horizon=12,
                forecast_grain="month")
    return FigureRegistry(figures={"Revenue": old, "Revenue Growth": new},
                          lead_forecast_metric="Revenue")


def test_metric_override_used_for_forecast_outlook():
    b = _bundle(figures=_dual_registry(),
               forecasts={"Revenue": _forecast(), "Revenue Growth": _forecast()})
    dl = build_decision_layer(b, metric="Revenue Growth")
    assert dl.forecast_outlook["metric"] == "Revenue Growth"
    assert "Revenue Growth is projected to decline 5%" in dl.forecast_outlook["statement"]


def test_metric_override_none_preserves_lead_forecast_metric_default():
    b = _bundle(figures=_dual_registry(),
               forecasts={"Revenue": _forecast(), "Revenue Growth": _forecast()})
    dl = build_decision_layer(b, metric=None)
    assert dl.forecast_outlook["metric"] == "Revenue"


def test_metric_override_never_calls_lead_metric_fallback(monkeypatch):
    """When metric is supplied, _lead_metric must not be consulted at all — even if it would
    return something different."""
    import decision_layer.engine as eng

    def _boom(*a, **kw):
        raise AssertionError("_lead_metric should not be called when metric= is supplied")

    monkeypatch.setattr(eng, "_lead_metric", _boom)
    b = _bundle(figures=_dual_registry(), forecasts={"Revenue Growth": _forecast()})
    dl = eng.build_decision_layer(b, metric="Revenue Growth")
    assert dl.forecast_outlook["metric"] == "Revenue Growth"


def test_metric_override_does_not_change_driver_or_risk_card_metric_fields():
    """RFC-001 is scoped to the forecast-outlook/briefing lead metric only — driver/risk/rec
    cards still carry whichever metric their own source object (Phase 28 generation, out of
    this RFC's scope) already had."""
    b = _bundle(drivers=[_driver()], risks=[_risk()], recs=[_rec()],
               figures=_dual_registry(), forecasts={"Revenue": _forecast()})
    dl = build_decision_layer(b, metric="Revenue Growth")
    assert dl.drivers[0]["metric"] == "Revenue"
    assert dl.risks[0]["metric"] == "Revenue"
    assert dl.recommendations[0]["metric"] == "Revenue"


def test_decision_layer_block_threads_metric_override():
    b = _bundle(figures=_dual_registry(),
               forecasts={"Revenue": _forecast(), "Revenue Growth": _forecast()})
    block = decision_layer_block(b, metric="Revenue Growth")
    assert block["forecastOutlook"]["metric"] == "Revenue Growth"


def test_decision_layer_block_byte_identical_when_metric_omitted():
    """Backward compatibility: omitting metric entirely and passing metric=None explicitly must
    produce the exact same output — no existing caller's behavior changes."""
    b = _bundle(drivers=[_driver()], risks=[_risk()], recs=[_rec()],
               figures=_registry(), forecasts={"Revenue": _forecast()})
    assert decision_layer_block(b) == decision_layer_block(b, metric=None)
