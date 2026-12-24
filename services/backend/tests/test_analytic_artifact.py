"""
Phase 30 — tests for the Analytic Artifact layer (single forecast/narrative per metric) and the
cross-surface consistency gate. Run: pytest tests/test_analytic_artifact.py -q
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from analytic_artifact import (
    MODEL_DISPLAY,
    build_artifacts,
    extract_surface_forecasts,
    forecast_metadata,
    validate_consistency,
)


# ── Synthetic ForecastResult + bundle ─────────────────────────────────────────────

def _fr(metric="Revenue", horizon=12, grain="month", model="mamba", conf=0.95,
        forecast=None, renderable=True):
    forecast = forecast if forecast is not None else [100.0 + i for i in range(horizon)]
    return SimpleNamespace(
        measure=metric, horizon=horizon, grain=grain, model=model, confidence=conf,
        quality_label="high", renderable=renderable,
        historical=[90.0, 95.0, 100.0], forecast=forecast,
        lower=[x - 5 for x in forecast], upper=[x + 5 for x in forecast],
        labels=[f"L{i}" for i in range(3 + horizon)],
        projected_value=forecast[-1], projected_growth_pct=14.0,
        scenario_best=forecast[-1] + 20, scenario_worst=forecast[-1] - 20,
        narrative=lambda: "Revenue is projected to grow.",
    )


def _bundle(forecasts=None, **kw):
    return SimpleNamespace(
        forecasts=forecasts or {"Revenue": _fr()},
        figures=SimpleNamespace(get=lambda m: SimpleNamespace(id=m.lower())),
        drivers=kw.get("drivers", []), risks=kw.get("risks", []),
        recommendations_v2=kw.get("recs", []), forecast_narratives={})


# ── Standardized metadata ──────────────────────────────────────────────────────────

def test_metadata_is_standardized():
    meta = forecast_metadata(_fr(horizon=12, grain="month", model="mamba"))
    assert meta.model == "Mamba SSM"          # never the raw "mamba"
    assert meta.horizon_days == 360 and meta.horizon_label == "360 Days"
    assert meta.confidence_pct == 95 and meta.interval_pct == 95
    assert meta.model_id == "mamba"           # raw id retained for debugging only


def test_metadata_day_grain_horizon():
    meta = forecast_metadata(_fr(horizon=360, grain="day"))
    assert meta.horizon_days == 360


# ── Artifact view (no recomputation) ───────────────────────────────────────────────

def test_build_artifacts_is_a_view_over_the_forecast():
    fr = _fr()
    arts = build_artifacts(_bundle({"Revenue": fr}))
    a = arts["Revenue"]
    assert a.artifact_id == "artifact-revenue"
    assert a.forecast_series == fr.forecast          # the SAME array, not a recomputation
    assert a.forecast.model == "Mamba SSM" and a.forecast.horizon_days == 360
    assert a.narrative and a.renderable


def test_artifact_carries_metric_risks_and_recs_only():
    risk = SimpleNamespace(metric="Revenue", title="r", type="concentration",
                           severity_label="moderate", impact="i", confidence=0.8)
    other = SimpleNamespace(metric="Orders", title="x", type="confidence",
                            severity_label="low", impact="i", confidence=0.5)
    rec = SimpleNamespace(metric="Revenue", action="do x", rationale="because",
                          urgency="high", confidence=0.8, type="growth", title="t")
    arts = build_artifacts(_bundle({"Revenue": _fr()}, risks=[risk, other], recs=[rec]))
    a = arts["Revenue"]
    assert len(a.risks) == 1 and a.risks[0]["title"] == "r"
    assert a.recommendations[0]["action"] == "do x"
    assert a.opportunities and "do x" in a.opportunities[0]


# ── Consistency gate ────────────────────────────────────────────────────────────────

def _forecast_node(metric, series, days, model, artifact_id="artifact-revenue", kind="widget"):
    node = {"type": "forecast", "metric": metric, "forecastDays": days, "model": model,
            "artifactId": artifact_id, "computedData": {"forecast": series}}
    return ({"widgets": [node]} if kind == "widget" else {"slides": [node]})


def test_consistency_passes_when_surfaces_match_artifact():
    fr = _fr(forecast=[100.0, 110.0, 120.0], horizon=3)
    arts = build_artifacts(_bundle({"Revenue": fr}))
    dash = _forecast_node("Revenue", [100.0, 110.0, 120.0], 90, MODEL_DISPLAY, kind="widget")
    pres = _forecast_node("Revenue", [100.0, 110.0, 120.0], 90, MODEL_DISPLAY, kind="slide")
    report = validate_consistency(arts, {"dashboard": dash, "presentation": pres})
    assert report.passed and report.consistency_score == 1.0
    assert report.checks == 2 and report.metrics_analyzed == ["Revenue"]
    assert report.artifact_ids["Revenue"] == "artifact-revenue"


def test_consistency_catches_different_forecast_curve():
    fr = _fr(forecast=[100.0, 110.0, 120.0], horizon=3)
    arts = build_artifacts(_bundle({"Revenue": fr}))
    dash = _forecast_node("Revenue", [100.0, 110.0, 120.0], 90, MODEL_DISPLAY, kind="widget")
    pres = _forecast_node("Revenue", [100.0, 111.0, 130.0], 90, MODEL_DISPLAY, kind="slide")  # diverged
    report = validate_consistency(arts, {"dashboard": dash, "presentation": pres})
    assert not report.passed
    assert any(m.field == "series" and m.surface == "presentation" for m in report.mismatches)
    assert report.consistency_score < 1.0


def test_consistency_catches_horizon_and_model_drift():
    fr = _fr(forecast=[100.0, 110.0, 120.0], horizon=3)
    arts = build_artifacts(_bundle({"Revenue": fr}))
    dash = _forecast_node("Revenue", [100.0, 110.0, 120.0], 90, MODEL_DISPLAY, kind="widget")
    pres = _forecast_node("Revenue", [100.0, 110.0, 120.0], 210, "mamba_ssm", kind="slide")  # T+7 vs T+10 + label
    report = validate_consistency(arts, {"dashboard": dash, "presentation": pres})
    fields = {(m.field, m.surface) for m in report.mismatches}
    assert ("horizon", "presentation") in fields and ("model", "presentation") in fields


def test_empty_forecast_curve_is_not_a_false_match():
    # A surface that ships an EMPTY curve (deferred to client) is simply not counted as a match.
    fr = _fr(forecast=[100.0, 110.0, 120.0], horizon=3)
    arts = build_artifacts(_bundle({"Revenue": fr}))
    dash = {"widgets": [{"type": "forecast", "metric": "Revenue", "forecastDays": 90,
                         "model": MODEL_DISPLAY, "computedData": {"forecast": []}}]}
    sfs = extract_surface_forecasts("dashboard", dash)
    assert sfs == []          # nothing extracted → cannot silently "pass"
