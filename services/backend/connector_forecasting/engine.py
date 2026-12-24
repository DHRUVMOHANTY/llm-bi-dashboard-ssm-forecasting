"""
Connector-backed forecasting engine (Phase 20.5, slice 3).

Builds time series from the semantic runtime and runs them through the Mamba SSM
forecasting service. Three properties the spec asks for:

  * **warehouse-backed** — the series comes from a semantic QuerySpec (any source),
    not a CSV column.
  * **grain-aware**      — the series is bucketed to the requested grain and the
    horizon is expressed in those grain units; future labels extend the same grain.
  * **grouped**          — with ``group_by`` the measure is forecast *per segment*
    (forecast by Region/Product), each segment's series projected independently and
    the SSM calls fanned out concurrently.

Metric-aware: ratio measures are forecast on their recomposed series but flagged as
approximate (projecting a ratio directly is less trustworthy than projecting its
additive parts). Results are cached in the reserved forecast namespace.
"""

from __future__ import annotations

import asyncio
import hashlib
import json

import pandas as pd
from starlette.concurrency import run_in_threadpool

import orchestration.forecasting_client as forecasting_client
from analytics_cache import default_cache, model_signature
from data_connectors.models import ConnectionConfig
from metric_engine.models import Additivity
from query_planner import OrderBy, QuerySpec, SortDir
from runtime_query_engine import default_engine
from semantic_cognition_adapter.selectors import primary_time_dimension

from .models import ConnectorForecastResult, ForecastSeries

_MIN_POINTS = 4          # below this the SSM can't learn; we return history only
_DEFAULT_TOP_GROUPS = 6  # cap segments so grouped forecasting stays bounded


async def forecast_semantic(
    config: ConnectionConfig,
    measure: str,
    *,
    group_by: str | None = None,
    time_grain: str = "month",
    horizon: int = 12,
    top_groups: int = _DEFAULT_TOP_GROUPS,
) -> ConnectorForecastResult:
    key = _cache_key(config, measure, group_by, time_grain, horizon)
    cached = default_cache.forecast.get(key)
    if cached is not None:
        return cached.model_copy(update={"cache_hit": True})

    bundle = await run_in_threadpool(default_engine.get_bundle, config)
    model, catalog = bundle.model, bundle.catalog
    time_dim = primary_time_dimension(model)

    result = ConnectorForecastResult(
        source_name=model.name, measure=measure, group_by=group_by,
        time_dimension=time_dim, time_grain=time_grain, horizon=horizon,
    )
    if time_dim is None:
        result.warnings.append("source has no time dimension — cannot forecast")
        return result
    mdef = catalog.get(measure)
    if mdef is None:
        result.warnings.append(f"unknown measure {measure!r}")
        return result
    if mdef.additivity is Additivity.NON_ADDITIVE:
        result.warnings.append(
            f"{measure} is a ratio — its forecast is approximate; forecasting its "
            f"additive components is more reliable"
        )

    if group_by:
        series = await _grouped_series(config, measure, group_by, time_dim,
                                       time_grain, horizon, top_groups)
    else:
        series = [await _single_series(config, measure, time_dim, time_grain, horizon)]
    result.series = series

    default_cache.forecast.put(key, result)
    return result


# ── series construction ───────────────────────────────────────────────────────────

async def _single_series(config, measure, time_dim, grain, horizon) -> ForecastSeries:
    rows = await run_in_threadpool(_run_rows, config, QuerySpec(
        measures=[measure], dimensions=[time_dim], time_grain=grain,
        order_by=[OrderBy(field=time_dim, direction=SortDir.ASC)],
    ))
    labels = [str(r.get(time_dim)) for r in rows if r.get(measure) is not None]
    vals = [float(r[measure]) for r in rows if r.get(measure) is not None]
    return await _forecast_series(None, vals, labels, measure, grain, horizon)


async def _grouped_series(config, measure, group_by, time_dim, grain, horizon, top_groups):
    rows = await run_in_threadpool(_run_rows, config, QuerySpec(
        measures=[measure], dimensions=[time_dim, group_by], time_grain=grain,
        order_by=[OrderBy(field=time_dim, direction=SortDir.ASC)],
    ))
    # group → ordered (label, value) pairs
    buckets: dict[str, list[tuple[str, float]]] = {}
    for r in rows:
        if r.get(measure) is None or r.get(group_by) is None:
            continue
        buckets.setdefault(str(r[group_by]), []).append((str(r[time_dim]), float(r[measure])))

    # rank segments by total magnitude, keep the top N (bounded fan-out)
    ranked = sorted(buckets.items(), key=lambda kv: sum(v for _, v in kv[1]), reverse=True)
    ranked = ranked[:top_groups]

    tasks = [
        _forecast_series(label, [v for _, v in pairs], [t for t, _ in pairs],
                         measure, grain, horizon)
        for label, pairs in ranked
    ]
    return list(await asyncio.gather(*tasks))


async def _forecast_series(label, vals, labels, measure, grain, horizon) -> ForecastSeries:
    series = ForecastSeries(label=label, historical=vals, history_labels=labels)
    if len(vals) < _MIN_POINTS:
        series.note = "series too short to forecast"
        return series
    try:
        res = await forecasting_client.forecast(
            time_series=vals, horizon=horizon, target_column=measure, model_type="mamba",
        )
    except Exception as exc:  # forecasting service down → degrade gracefully
        series.note = f"forecasting unavailable: {exc}"
        return series
    series.forecast = [float(x) for x in res.get("forecast", [])]
    series.lower = [float(x) for x in res.get("confidence_lower", [])]
    series.upper = [float(x) for x in res.get("confidence_upper", [])]
    series.model = res.get("model", "unavailable")
    series.forecast_labels = _future_labels(labels[-1] if labels else None, grain, horizon)
    return series


# ── helpers ───────────────────────────────────────────────────────────────────────

def _run_rows(config, spec) -> list[dict]:
    try:
        return default_engine.run(config, spec).rows
    except Exception:
        return []


_GRAIN_OFFSET = {
    "day": pd.DateOffset(days=1),
    "week": pd.DateOffset(weeks=1),
    "month": pd.DateOffset(months=1),
    "quarter": pd.DateOffset(months=3),
    "year": pd.DateOffset(years=1),
}


def _future_labels(last_label: str | None, grain: str, horizon: int) -> list[str]:
    """Extend the time axis ``horizon`` steps at the given grain (e.g. next 12 months)."""
    if not last_label:
        return []
    offset = _GRAIN_OFFSET.get(grain, pd.DateOffset(months=1))
    try:
        cur = pd.to_datetime(last_label)
    except Exception:
        return []
    out: list[str] = []
    for _ in range(horizon):
        cur = cur + offset
        out.append(cur.strftime("%Y-%m-%d"))
    return out


def _cache_key(config, measure, group_by, grain, horizon) -> str:
    payload = {
        "m": model_signature(config), "measure": measure, "group": group_by,
        "grain": grain, "horizon": horizon,
    }
    return "fc:" + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:18]
