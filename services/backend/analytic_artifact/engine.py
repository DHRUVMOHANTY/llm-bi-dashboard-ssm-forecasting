"""
Phase 30 — building MetricArtifacts (read-only views) and validating cross-surface consistency.

build_artifacts(bundle): one MetricArtifact per forecast metric, assembled from the bundle's
EXISTING ForecastResult + Figure Registry + drivers/risks/recommendations. No recomputation.

validate_consistency(artifacts, surfaces): extract what each surface rendered and assert it
matches the artifact — same forecast series, same horizon, same model. Produces the report.
"""
from __future__ import annotations

import re

from .metadata import MODEL_DISPLAY, forecast_metadata, horizon_days_of
from .models import (
    ConsistencyReport,
    ForecastMismatch,
    MetricArtifact,
    SurfaceForecast,
)


def _slug(metric: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (metric or "").lower()).strip("_") or "metric"


def artifact_id_for(metric: str) -> str:
    return f"artifact-{_slug(metric)}"


# ── Build (read-only view over the bundle) ─────────────────────────────────────────

def build_artifacts(bundle) -> dict[str, MetricArtifact]:
    """One MetricArtifact per forecast metric. Pure view — no forecasting, no I/O."""
    if bundle is None:
        return {}
    forecasts = getattr(bundle, "forecasts", None) or {}
    figures = getattr(bundle, "figures", None)
    drivers = list(getattr(bundle, "drivers", None) or [])
    risks = list(getattr(bundle, "risks", None) or [])
    recs = list(getattr(bundle, "recommendations_v2", None) or [])
    fnarr = getattr(bundle, "forecast_narratives", None) or {}

    out: dict[str, MetricArtifact] = {}
    for metric, fr in forecasts.items():
        if fr is None:
            continue
        meta = forecast_metadata(fr)
        fig = figures.get(metric) if figures is not None else None
        out[metric] = MetricArtifact(
            artifact_id=artifact_id_for(metric),
            metric_id=metric,
            figure_id=getattr(fig, "id", None),
            historical_series=list(getattr(fr, "historical", []) or []),
            forecast_series=list(getattr(fr, "forecast", []) or []),
            lower=list(getattr(fr, "lower", []) or []),
            upper=list(getattr(fr, "upper", []) or []),
            labels=list(getattr(fr, "labels", []) or []),
            forecast=meta,
            renderable=bool(getattr(fr, "renderable", False)),
            projected_value=getattr(fr, "projected_value", None),
            projected_growth_pct=getattr(fr, "projected_growth_pct", None),
            scenario_best=getattr(fr, "scenario_best", None),
            scenario_worst=getattr(fr, "scenario_worst", None),
            narrative=_narrative(fr, fnarr.get(metric)),
            opportunities=_opportunities(metric, drivers, recs),
            risks=[_risk_view(r) for r in risks if _m(r) == metric],
            recommendations=[_rec_view(r) for r in recs if _m(r) == metric],
        )
    return out


def _narrative(fr, fnarrative) -> str:
    if fnarrative is not None:
        parts = [getattr(fnarrative, "headline", ""), getattr(fnarrative, "base_case", ""),
                 getattr(fnarrative, "confidence_statement", "")]
        text = " ".join(p for p in parts if p)
        if text:
            return text
    fn = getattr(fr, "narrative", None)
    if callable(fn):
        try:
            return fn()
        except Exception:
            return ""
    return ""


def _opportunities(metric, drivers, recs) -> list[str]:
    out: list[str] = []
    for r in recs:
        if _m(r) == metric and getattr(r, "type", "") in ("growth", "opportunity"):
            out.append(getattr(r, "action", "") or getattr(r, "title", ""))
    for d in drivers:
        if _m(d) == metric and getattr(d, "direction", "") == "positive" \
                and getattr(d, "driver_type", "") in ("growth", "concentration"):
            out.append(getattr(d, "explanation", ""))
    return [o for o in out if o][:5]


def _risk_view(r) -> dict:
    return {"title": _g(r, "title"), "type": _g(r, "type"), "severity": _g(r, "severity_label"),
            "impact": _g(r, "impact"), "confidence": _g(r, "confidence")}


def _rec_view(r) -> dict:
    return {"action": _g(r, "action"), "rationale": _g(r, "rationale"),
            "urgency": _g(r, "urgency"), "confidence": _g(r, "confidence")}


# ── Validate (does every surface render the artifact?) ─────────────────────────────

def extract_surface_forecasts(surface: str, schema: dict) -> list[SurfaceForecast]:
    """Pull the forecast(s) a rendered surface schema actually shows. Dashboards carry forecast
    WIDGETS; presentations carry forecast SLIDES; both expose computedData.forecast + forecastDays."""
    if not isinstance(schema, dict):
        return []
    out: list[SurfaceForecast] = []
    nodes = list(schema.get("widgets", []) or []) + list(schema.get("slides", []) or [])
    for n in nodes:
        if not isinstance(n, dict) or n.get("type") != "forecast":
            continue
        cd = n.get("computedData", {}) or {}
        series = list(cd.get("forecast", []) or [])
        if not series:
            continue  # an empty curve means the surface deferred computation — caught separately
        out.append(SurfaceForecast(
            surface=surface, metric=n.get("metric", "") or "",
            forecast_series=[round(float(x), 4) for x in series],
            horizon_days=n.get("forecastDays"),
            model=n.get("model"),
            artifact_id=n.get("artifactId"),
        ))
    return out


def validate_consistency(artifacts: dict[str, MetricArtifact],
                         surfaces: dict[str, dict]) -> ConsistencyReport:
    """Compare every surface's rendered forecast to the canonical artifact. Exact series match,
    same horizon (days), same model label. Any divergence is a named mismatch."""
    report = ConsistencyReport(
        metrics_analyzed=sorted(artifacts.keys()),
        artifact_ids={m: a.artifact_id for m, a in artifacts.items()},
        surfaces_checked=sorted(surfaces.keys()),
    )
    for surface, schema in surfaces.items():
        for sf in extract_surface_forecasts(surface, schema):
            art = artifacts.get(sf.metric)
            if art is None:
                continue  # surface forecast for a non-artifact metric — not a consistency target
            report.checks += 1
            expected = [round(float(x), 4) for x in art.forecast_series]
            if sf.forecast_series != expected:
                report.mismatches.append(ForecastMismatch(
                    metric=sf.metric, surface=surface, field="series",
                    expected=f"{len(expected)} pts (artifact)",
                    actual=f"{len(sf.forecast_series)} pts differ"))
            if sf.horizon_days is not None and sf.horizon_days != art.forecast.horizon_days:
                report.mismatches.append(ForecastMismatch(
                    metric=sf.metric, surface=surface, field="horizon",
                    expected=str(art.forecast.horizon_days), actual=str(sf.horizon_days)))
            if sf.model is not None and sf.model != MODEL_DISPLAY:
                report.mismatches.append(ForecastMismatch(
                    metric=sf.metric, surface=surface, field="model",
                    expected=MODEL_DISPLAY, actual=str(sf.model)))

    report.passed = not report.mismatches
    failed = len({(m.metric, m.surface, m.field) for m in report.mismatches})
    report.consistency_score = round(1.0 - failed / report.checks, 3) if report.checks else 1.0
    return report


def verify_session_forecast_consistency(session) -> ConsistencyReport:
    """Phase 30 gate for the studio PACKAGE flow: validate that every generated surface rendered
    the SAME forecast as the metric's artifact, and stamp the Analytics Consistency Report onto
    the dashboard schema. Source of truth: session.analytics_bundle.artifacts. No bundle → pass."""
    bundle = getattr(session, "analytics_bundle", None)
    artifacts = getattr(bundle, "artifacts", None) or (build_artifacts(bundle) if bundle else {})
    if not artifacts:
        return ConsistencyReport()

    schemas = getattr(session, "schemas", {}) or {}
    surfaces: dict[str, dict] = {}
    dash_schema = None
    for art in getattr(session, "artifacts", []) or []:
        schema = schemas.get(art.id)
        if schema is None:
            continue
        surfaces[art.kind] = schema
        if art.kind == "dashboard":
            dash_schema = schema

    report = validate_consistency(artifacts, surfaces)
    target = dash_schema if dash_schema is not None else next(iter(surfaces.values()), None)
    if isinstance(target, dict):
        target["analyticsConsistency"] = report.model_dump()
    return report


# ── small helpers ──────────────────────────────────────────────────────────────────

def _m(x):
    return getattr(x, "metric", None)


def _g(x, name, default=""):
    return getattr(x, name, default)
