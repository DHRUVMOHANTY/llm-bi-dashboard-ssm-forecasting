"""
Phase 29B.2 — tests for the Risk Engine.

Risks must be evidence-backed and never fabricated. A flat / stable / positive business with
no adverse evidence yields []. Run: pytest tests/test_risk_engine.py -q
"""
from __future__ import annotations

from driver_engine import Driver
from intelligence_layer.figures import Figure, FigureRegistry
from risk_engine import Risk, build_risks


# ── Builders for synthetic intelligence ──────────────────────────────────────────

def _registry(metric="Revenue", delta_pct=None, forecast_growth=None, lead=True):
    fig = Figure(id=metric.lower(), metric=metric, value=1000.0, value_format="currency",
                 period="YoY", delta_pct=delta_pct, forecast_growth=forecast_growth,
                 forecast_horizon=12, forecast_grain="month")
    return FigureRegistry(figures={metric: fig},
                          lead_forecast_metric=metric if lead else None)


def _forecast(confidence=0.9, quality=0.9, label="high", points=24, historical=None, horizon=12):
    class _F:
        pass
    f = _F()
    f.confidence = confidence
    f.forecast_quality = quality
    f.quality_label = label
    f.history_points = points
    f.historical = historical or [100.0] * points
    f.horizon = horizon
    f.grain = "month"
    return f


def _conc_driver(metric="Revenue", value="Western Europe", pct=62.0, dim="Region"):
    return Driver(metric=metric, driver_type="concentration", dimension=dim,
                  dimension_value=value, contribution_to_change=620.0, contribution_pct=pct,
                  direction="positive", explanation=f"{metric} growth is concentrated — {value} "
                  f"alone drove {pct:.0f}% of the change YoY.", confidence=0.8, period="YoY")


def _pvm_driver(metric="Revenue", dtype="volume", pct=85.0):
    return Driver(metric=metric, driver_type=dtype, dimension=None, dimension_value=None,
                  contribution_to_change=850.0, contribution_pct=pct, direction="positive",
                  explanation=f"{metric} growth was driven primarily by {dtype}.",
                  confidence=0.8, period="YoY")


# ── Case 1 — concentration ────────────────────────────────────────────────────────

def test_case1_single_region_drives_majority_growth_is_concentration_risk():
    risks = build_risks(figures=_registry("Revenue", delta_pct=20.0),  # no positive forecast → realised framing
                        drivers=[_conc_driver(pct=62.0)],
                        forecasts={"Revenue": _forecast()})
    conc = [r for r in risks if r.type == "concentration"]
    assert conc, f"expected a concentration risk, got {[r.type for r in risks]}"
    r = conc[0]
    assert "Western Europe" in r.title and r.metric == "Revenue"
    assert r.evidence and any("62%" in e for e in r.evidence)
    assert r.impact and r.mitigation and r.timeframe


def test_concentration_with_positive_forecast_is_forecast_risk():
    risks = build_risks(figures=_registry("Revenue", delta_pct=20.0, forecast_growth=12.0),
                        drivers=[_conc_driver(pct=70.0)],
                        forecasts={"Revenue": _forecast()})
    types = [r.type for r in risks]
    assert "forecast" in types
    fr = next(r for r in risks if r.type == "forecast")
    assert "Western Europe" in fr.impact and "projected" in fr.impact.lower()


# ── Case 2 — confidence ───────────────────────────────────────────────────────────

def test_case2_low_forecast_confidence_is_confidence_risk():
    risks = build_risks(figures=_registry("Revenue", delta_pct=4.0),
                        drivers=[],
                        forecasts={"Revenue": _forecast(confidence=0.3, quality=0.3,
                                                        label="low", points=4,
                                                        historical=[100, 90, 110, 95])})
    conf = [r for r in risks if r.type == "confidence"]
    assert conf, f"expected a confidence risk, got {[r.type for r in risks]}"
    assert any("history" in e.lower() or "confidence" in e.lower() for e in conf[0].evidence)


# ── Case 3 — deceleration ─────────────────────────────────────────────────────────

def test_case3_strong_history_weak_forecast_is_deceleration_risk():
    risks = build_risks(figures=_registry("Revenue", delta_pct=30.0, forecast_growth=6.0),
                        drivers=[],
                        forecasts={"Revenue": _forecast()})
    decel = [r for r in risks if r.type == "deceleration"]
    assert decel, f"expected a deceleration risk, got {[r.type for r in risks]}"
    r = decel[0]
    assert any("30%" in e and "6%" in e for e in r.evidence)
    assert "slowdown" in " ".join(r.evidence).lower() or "decelerat" in r.title.lower()


# ── Case 4 — flat business → no risks ─────────────────────────────────────────────

def test_case4_flat_business_no_risks():
    risks = build_risks(figures=_registry("Revenue", delta_pct=-0.3, forecast_growth=1.0),
                        drivers=[],   # flat → driver engine emitted nothing
                        forecasts={"Revenue": _forecast()})
    assert risks == []


# ── Case 5 — stable business, no material evidence → no risks ─────────────────────

def test_case5_stable_business_no_material_evidence_no_risks():
    risks = build_risks(figures=_registry("Revenue", delta_pct=2.0, forecast_growth=2.0),
                        drivers=[],
                        forecasts={"Revenue": _forecast(historical=[100, 101, 99, 100, 102, 100])})
    assert risks == []


# ── Case 6 — positive, diversified, strong forecast → no risks ────────────────────

def test_case6_positive_diversified_strong_forecast_no_risks():
    # Broad growth: no concentration driver, healthy forecast that tracks history.
    diversified = [
        Driver(metric="Revenue", driver_type="growth", dimension="Region", dimension_value="A",
               contribution_to_change=120.0, contribution_pct=34.0, direction="positive",
               explanation="A contributed 34% of Revenue growth YoY.", confidence=0.6, period="YoY"),
        Driver(metric="Revenue", driver_type="growth", dimension="Region", dimension_value="B",
               contribution_to_change=115.0, contribution_pct=33.0, direction="positive",
               explanation="B contributed 33% of Revenue growth YoY.", confidence=0.6, period="YoY"),
    ]

    class _Pol:
        class polarity:
            value = "positive"
        positive_weight = 0.9
        negative_weight = 0.0

    risks = build_risks(figures=_registry("Revenue", delta_pct=18.0, forecast_growth=16.0),
                        drivers=diversified,
                        forecasts={"Revenue": _forecast()},
                        polarity=_Pol())
    assert risks == []


# ── Dependency + volatility ───────────────────────────────────────────────────────

def test_single_pvm_factor_is_dependency_risk():
    risks = build_risks(figures=_registry("Revenue", delta_pct=15.0),
                        drivers=[_pvm_driver(dtype="volume", pct=88.0)],
                        forecasts={"Revenue": _forecast()})
    dep = [r for r in risks if r.type == "dependency"]
    assert dep and "volume" in dep[0].title
    assert "second" in dep[0].mitigation.lower() or "lever" in dep[0].mitigation.lower()


def test_volatile_history_is_volatility_risk():
    risks = build_risks(figures=_registry("Revenue", delta_pct=5.0),
                        drivers=[],
                        forecasts={"Revenue": _forecast(quality=0.4, label="low",
                                                        historical=[100, 200, 50, 250, 40, 220])})
    vol = [r for r in risks if r.type == "volatility"]
    assert vol, f"expected a volatility risk, got {[r.type for r in risks]}"
    assert any("%" in e for e in vol[0].evidence)


# ── Materiality + structure ───────────────────────────────────────────────────────

def test_weak_concentration_below_threshold_dropped():
    # 55% is below the 60% concentration floor → the driver engine wouldn't even mark it
    # concentration, and a hand-built one below threshold yields no risk.
    risks = build_risks(figures=_registry("Revenue", delta_pct=20.0),
                        drivers=[_conc_driver(pct=55.0)],
                        forecasts={"Revenue": _forecast()})
    assert [r for r in risks if r.type == "concentration"] == []


def test_risk_fields_present_and_scored():
    risks = build_risks(figures=_registry("Revenue", delta_pct=30.0, forecast_growth=5.0),
                        drivers=[_conc_driver(pct=80.0)],
                        forecasts={"Revenue": _forecast()})
    assert risks
    r = risks[0]
    assert isinstance(r, Risk)
    for f in ("title", "type", "severity", "severity_label", "confidence", "score",
              "evidence", "impact", "mitigation", "timeframe", "metric"):
        assert hasattr(r, f)
    assert 0.0 <= r.severity <= 1.0 and 0.0 <= r.confidence <= 1.0
    assert r.score == round(r.severity * r.confidence, 3)
    assert r.severity_label in ("low", "moderate", "high")


def test_no_metric_no_risks():
    assert build_risks(figures=None, drivers=[], forecasts={}) == []
