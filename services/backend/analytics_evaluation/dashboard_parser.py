"""
Phase 70 — Dashboard Parser: raw rendered schema -> :class:`~.models.ParsedDashboard`.

Every field is read directly off the SAME ``DashboardSchema`` JSON the frontend already renders
(``schema_assembler``/``query_dashboard``'s output) — no re-computation, no re-running the
pipeline. Defensive throughout: a missing or malformed section produces an honestly-empty field,
never a fabricated placeholder.
"""
from __future__ import annotations

from .dashboard_loader import RawDashboardFile, classify_domain
from .models import (
    ConfidenceRecord, DriverRecord, ForecastRecord, KPIRecord, ParsedDashboard,
    RecommendationRecord, RiskRecord,
)


def _as_list(value) -> list:
    return value if isinstance(value, list) else []


def _as_dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _parse_kpis(schema: dict) -> list[KPIRecord]:
    out = []
    for w in _as_list(schema.get("widgets")):
        if not isinstance(w, dict) or w.get("type") != "kpi":
            continue
        computed = _as_dict(w.get("computedData"))
        comparison = _as_dict(w.get("comparison"))
        change = computed.get("changePercent")
        if change is None:
            change = comparison.get("changePercent")
        out.append(KPIRecord(metric=w.get("metric") or w.get("title") or "", format=w.get("format") or "",
                              value=computed.get("value"), change_pct=change))
    return out


def _parse_drivers(schema: dict) -> list[DriverRecord]:
    dl = _as_dict(schema.get("decisionLayer"))
    out = []
    for d in _as_list(dl.get("drivers")):
        if not isinstance(d, dict):
            continue
        out.append(DriverRecord(title=d.get("title", ""), metric=d.get("metric", ""),
                                 contribution_pct=d.get("contributionPct"), confidence=d.get("confidence"),
                                 evidence=d.get("evidence", "") or ""))
    return out


def _parse_risks(schema: dict) -> list[RiskRecord]:
    dl = _as_dict(schema.get("decisionLayer"))
    out = []
    for r in _as_list(dl.get("risks")):
        if not isinstance(r, dict):
            continue
        ev = r.get("evidence")
        ev_tuple = tuple(ev) if isinstance(ev, list) else ((ev,) if ev else ())
        out.append(RiskRecord(title=r.get("title", ""), metric=r.get("metric", ""),
                               severity=r.get("severity"), confidence=r.get("confidence"), evidence=ev_tuple))
    return out


def _parse_recommendations(schema: dict) -> list[RecommendationRecord]:
    dl = _as_dict(schema.get("decisionLayer"))
    source = _as_list(dl.get("recommendations")) or _as_list(schema.get("recommendations"))
    out = []
    for r in source:
        if not isinstance(r, dict):
            continue
        out.append(RecommendationRecord(
            title=r.get("title", ""), metric=r.get("metric", ""), action=r.get("action", "") or "",
            rationale=r.get("rationale", "") or "",
            expected_impact=r.get("expectedImpact") or r.get("expected_impact") or "",
            confidence=r.get("confidence"),
            supporting_drivers=tuple(r.get("supportingDrivers") or r.get("supporting_drivers") or ()),
            supporting_risks=tuple(r.get("supportingRisks") or r.get("supporting_risks") or ()),
            supporting_forecasts=tuple(r.get("supportingForecasts") or r.get("supporting_forecasts") or ())))
    return out


def _parse_forecasts(schema: dict) -> list[ForecastRecord]:
    narrative = _as_dict(schema.get("forecastNarrative"))
    narrative_metric = narrative.get("metric")
    has_scenarios = bool(narrative.get("bestCase")) and bool(narrative.get("worstCase"))
    out = []
    for f in _as_list(schema.get("forecast")):
        if not isinstance(f, dict):
            continue
        metric = f.get("selected_metric") or f.get("metric") or ""
        out.append(ForecastRecord(
            metric=metric, confidence=f.get("confidence") or f.get("forecast_quality"),
            quality_label=f.get("quality_label", "") or "", horizon=f.get("horizon"),
            has_scenarios=has_scenarios and metric == narrative_metric))
    return out


def _parse_confidence(schema: dict) -> ConfidenceRecord:
    canonical = _as_dict(schema.get("canonicalConfidence"))
    di = _as_dict(schema.get("decisionIntelligence"))
    dconf = _as_dict(di.get("decisionConfidence"))
    if not dconf:
        dl = _as_dict(schema.get("decisionLayer"))
        ld = _as_dict(dl.get("leadershipDecision"))
        dconf = _as_dict(ld.get("confidenceExplanation"))
    factors = {k: v for k, v in dconf.items()
               if k in ("forecastConfidence", "entityConfidence", "riskCertainty", "opportunityQuality",
                        "driverReliability", "traceability") and isinstance(v, (int, float))}
    reasons = tuple(dconf.get("reasons") or ())
    score = canonical.get("score")
    if score is None:
        score = dconf.get("score")
    label = canonical.get("label") or dconf.get("label") or ""
    return ConfidenceRecord(score=score, label=label, factors=factors, reasons=reasons)


def _executive_summary_text(schema: dict) -> str:
    summary = schema.get("executiveSummary")
    if isinstance(summary, dict):
        return summary.get("summary", "") or ""
    if isinstance(summary, str):
        return summary
    return ""


def parse_dashboard(raw: RawDashboardFile, *, generated_fresh: bool = False) -> ParsedDashboard:
    schema = raw.schema
    return ParsedDashboard(
        dashboard_id=schema.get("dashboardId") or raw.file_name,
        file_name=raw.file_name,
        domain=classify_domain(schema),
        dataset_id=str(schema.get("datasetId") or ""),
        generated_date=raw.mtime,
        headline=schema.get("headline") or "",
        executive_summary=_executive_summary_text(schema),
        kpis=_parse_kpis(schema),
        drivers=_parse_drivers(schema),
        risks=_parse_risks(schema),
        recommendations=_parse_recommendations(schema),
        forecasts=_parse_forecasts(schema),
        confidence=_parse_confidence(schema),
        generated_fresh=generated_fresh,
        raw=schema,
    )


def load_parsed_dashboards(raw_files: list[RawDashboardFile],
                           fresh_file_names: frozenset[str] = frozenset()) -> list[ParsedDashboard]:
    return [parse_dashboard(f, generated_fresh=f.file_name in fresh_file_names) for f in raw_files]
