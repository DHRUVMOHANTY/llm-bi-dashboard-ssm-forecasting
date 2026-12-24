"""
Evidence Coverage Sprint — engine.

The narrow, render-facing evidence path is, by design, scoped to a handful of metrics:
  - ``query_dashboard.forecast_enrich.select_forecast_measures`` forecasts at most 4 measures
    (the headline + COUNT-role measures only).
  - ``driver_engine.build_drivers`` / ``risk_engine.build_risks`` / ``recommendation_engine.
    build_recommendations`` are architecturally single-metric — they explain the ONE lead
    (headline) metric, by design (Phase 29B.1/29B.2/29B.3: decision support around the chosen
    headline, not a KPI-wide sweep).

This module computes the SAME evidence — literally the same generator functions, same
materiality gates, same graceful "nothing supportable" behaviour — for a much wider candidate
set (every ranked measure, up to ``cap``), and stores the result in a NEW, additive location
(:class:`EvidenceCoverage`) that nothing else in the platform currently reads. It changes no
ranking input and renders nothing — see the module docstrings on ``EvidenceCoverage``/
``MetricEvidence`` and this sprint's own governing rule ("ranking behaviour UNCHANGED").

No fabrication: a candidate that cannot support forecasting (too little history, non-numeric
series, …) gets ``forecast=None`` with the underlying engine's own ``reason``; a candidate with
no material driver/risk/recommendation legitimately gets an empty list — exactly the existing
engines' own "no evidence → no output" discipline, just exercised over more inputs.
"""
from __future__ import annotations

from .models import EvidenceCoverage, MetricEvidence

_DEFAULT_CAP = 25  # generous — at or above every canonical domain's observed candidate count (max 21)


def _candidate_metrics(ranking, cap: int) -> list[str]:
    """Every ranked profile, most-important first — deliberately NOT filtered by role/class.

    ``select_forecast_measures``'s COUNT-only filter and ``forecast_target``'s excluded roles
    (RATIO/PER_UNIT/RATIO_RAW/INVENTORY_LEVEL/OTHER) are exactly the historical limitation this
    sprint targets — those are the roles most starved of evidence today (see
    EVIDENCE_ROOT_CAUSE.md). The forecast orchestrator itself is additivity-agnostic (it forecasts
    whatever time series the semantic runtime produces for the measure and reports its own
    unavailability reason when it can't) — so nothing here needs to reproduce that role filter.
    """
    if ranking is None:
        return []
    profiles = sorted(ranking.profiles, key=lambda p: (-p.importance_score, p.name))
    return [p.name for p in profiles][:cap]


async def build_evidence_coverage(config, *, ranking, bundle, model=None, findings=None,
                                  adapter=None, polarity=None, time_grain: str = "month",
                                  cap: int = _DEFAULT_CAP) -> EvidenceCoverage:
    """Compute forecast/driver/risk/recommendation evidence for up to ``cap`` ranked candidates.

    Non-fatal by construction: any per-metric failure degrades that metric's evidence to empty,
    never sinks the whole computation (mirrors ``intelligence_layer``'s own ``_safe_build_*``
    discipline).
    """
    coverage = EvidenceCoverage(cap=cap)
    if ranking is None:
        return coverage

    metrics = _candidate_metrics(ranking, cap)
    coverage.candidates = metrics
    if not metrics:
        return coverage

    try:
        from enterprise_narrative import orchestrator as forecast_orchestrator
        forecasts = await forecast_orchestrator.get_forecasts(config, metrics, grain=time_grain)
    except Exception:
        forecasts = {}

    figures = getattr(bundle, "figures", None)

    for m in metrics:
        me = MetricEvidence(metric=m)
        fc = forecasts.get(m)
        if fc is not None and getattr(fc, "renderable", False):
            me.forecast = fc
        elif fc is not None:
            me.forecast_unavailable_reason = getattr(fc, "reason", None) or "did not clear quality threshold"
        else:
            me.forecast_unavailable_reason = "no forecast computed for this metric"

        me.drivers = _safe_drivers(config, metric=m, registry=figures, ranking=ranking,
                                   model=model, findings=findings)
        me.risks = _safe_risks(figures=figures, drivers=me.drivers, forecasts=forecasts,
                               ranking=ranking, polarity=polarity, lead_metric=m, adapter=adapter)
        me.recommendations = _safe_recommendations(
            figures=figures, drivers=me.drivers, risks=me.risks, forecasts=forecasts,
            ranking=ranking, lead_metric=m, adapter=adapter)
        coverage.by_metric[m] = me

    return coverage


def promote_evidence(bundle, evidence_coverage, metric: str) -> bool:
    """RFC-003 — Evidence Coverage Promotion.

    ``evidence_coverage`` already computed drivers/risks/recommendations for ``metric`` using the
    SAME engine functions the narrow, render-facing path uses (just called with an explicit metric
    instead of each engine's own lead-metric fallback) — see ``build_evidence_coverage`` above. This
    promotes that already-computed evidence onto ``bundle``, replacing ``bundle.drivers``/``risks``/
    ``recommendations_v2`` in place, so every consumer of ``bundle`` downstream (decision_layer,
    root-cause, narrative authority, QA, analytics evaluation) sees evidence anchored to the metric
    the headline actually names.

    No new evidence is generated and no other bundle field is touched. A no-op (returns ``False``,
    ``bundle`` unmodified) when ``evidence_coverage`` has no entry for ``metric`` — the caller is
    expected to leave the existing (possibly mismatched) evidence in place rather than fabricate a
    substitute. An entry with an empty ``drivers``/``risks``/``recommendations`` list is promoted as
    empty — that is the underlying engine's own honest "nothing material" answer, not a gap this
    function should paper over.
    """
    if bundle is None or evidence_coverage is None or not metric:
        return False
    me = evidence_coverage.by_metric.get(metric)
    if me is None:
        return False
    bundle.drivers = me.drivers
    bundle.risks = me.risks
    bundle.recommendations_v2 = me.recommendations
    return True


def _safe_drivers(config, **kw) -> list:
    try:
        from driver_engine.engine import build_drivers
        return build_drivers(config, **kw)
    except Exception:
        return []


def _safe_risks(**kw) -> list:
    try:
        from risk_engine.engine import build_risks
        return build_risks(**kw)
    except Exception:
        return []


def _safe_recommendations(**kw) -> list:
    try:
        from recommendation_engine.engine import build_recommendations
        return build_recommendations(**kw)
    except Exception:
        return []
