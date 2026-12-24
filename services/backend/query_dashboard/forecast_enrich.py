"""
Forecast enrichment for dashboards (Phase 22.5, slice 5; Phase 26 S1 wired).

Routes through the ForecastOrchestrator (enterprise_narrative) so every surface
shares the same cached ForecastResult objects within a single generation pipeline.
The ForecastResult is a strict subclass of ForecastConfidence, so all downstream
dashboard builder code is fully backward-compatible.
"""
from __future__ import annotations

from dashboard_intelligence.forecast_confidence import ForecastConfidence
from enterprise_narrative import orchestrator
from enterprise_narrative.forecast_orchestrator import ForecastResult


async def compute_forecast_confidences(
    config, measures: list[str], time_grain: str = "month", horizon: int = 12,
) -> dict[str, ForecastResult]:
    """Forecast each measure via the orchestrator → {measure: ForecastResult}.

    Results are cached by the orchestrator for the lifetime of the process, so a
    presentation builder requesting the same metric in the same studio session hits
    the cache and skips the Mamba call entirely.
    """
    uniq = [m for i, m in enumerate(measures) if m and m not in measures[:i]]
    if not uniq:
        return {}
    return await orchestrator.get_forecasts(config, uniq, grain=time_grain, horizon=horizon)


async def forecasts_for(config, time_grain: str = "month", horizon: int = 12) -> dict[str, ForecastConfidence]:
    """One call: resolve the dashboard's forecast measures and project them via Mamba.
    The async generation paths await this and hand the result to the sync builder."""
    from starlette.concurrency import run_in_threadpool

    from metric_intelligence import build_metric_ranking
    from runtime_query_engine import default_engine

    bundle = await run_in_threadpool(default_engine.get_bundle, config)
    ranking = await run_in_threadpool(build_metric_ranking, bundle.model, bundle.catalog)
    measures = select_forecast_measures(bundle.model, bundle.catalog, ranking)
    return await compute_forecast_confidences(config, measures, time_grain, horizon)


def select_forecast_measures(model, catalog, ranking, cap: int = 4) -> list[str]:
    """The measures the Forecast & Outlook section will project — the strategic headline
    (Revenue) plus every business count (Orders/Customers/Products) — so callers know
    exactly what to feed the Mamba engine. Same resolution the builder uses, so keys align."""
    from dashboard_intelligence import build_context
    from metric_intelligence.models import MetricRole
    from semantic_cognition_adapter.selectors import primary_time_dimension

    ctx = build_context(model, catalog, ranking, primary_time_dimension(model))
    counts = [p.name for p in ranking.profiles if p.role is MetricRole.COUNT]
    out: list[str] = []
    for m in [ctx.headline, *counts]:
        if m and m not in out:
            out.append(m)
    return out[:cap]
