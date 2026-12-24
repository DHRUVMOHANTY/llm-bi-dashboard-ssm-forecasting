"""
Phase 29B.1 — the Driver Engine.

For each strategic metric, decompose its CHANGE (current period vs comparison period) into the
dimension values and the price/volume effects that caused it. This is contribution-to-change,
never contribution-to-total — so the platform answers "why did Revenue change?" with
"Western Europe drove 62% of the growth," not "Western Europe is the largest region."

Two decompositions:
  - by dimension (growth / decline / concentration drivers): Δ per dimension value, ranked.
  - price–volume–mix (volume / rate drivers): for a metric with a volume companion measure,
    split Δ into a volume effect (Δqty × prior price) and a rate effect (Δprice × current qty).

Pure functions (`decompose_by_dimension`, `pvm_decompose`) compute the drivers from already-
fetched period values and are independently testable. `build_drivers` runs the semantic-runtime
queries (reusing the time_intelligence YoY trailing-12-month windows) and orchestrates them.
"""
from __future__ import annotations

from datetime import date

from .models import Driver

_EPS = 1e-9


# ── Pure decompositions ─────────────────────────────────────────────────────────

def decompose_by_dimension(
    metric: str,
    dimension: str,
    period_values: dict[str, tuple[float, float]],
    *,
    period: str = "YoY",
    top_n: int = 3,
    min_share_pct: float = 5.0,
    concentration_pct: float = 60.0,
) -> list[Driver]:
    """Rank a dimension's values by their contribution to the metric's Δ.

    Args:
        period_values: {dimension_value: (current, comparison)} for the metric.
    Returns:
        Drivers (concentration first if applicable, then top contributors-to-change).
    """
    items = [(v, cur - prev) for v, (cur, prev) in period_values.items()]
    total = sum(d for _, d in items)
    if abs(total) < _EPS:
        return []
    grew = total > 0
    word = "growth" if grew else "decline"
    ranked = sorted(items, key=lambda x: -abs(x[1]))

    drivers: list[Driver] = []
    for i, (value, delta) in enumerate(ranked[:top_n]):
        pct = delta / total * 100.0
        if abs(pct) < min_share_pct:
            continue
        same_dir = (delta > 0) == grew
        lead = "primarily driven by" if (i == 0 and same_dir) else ("also driven by" if same_dir else "partly offset by")
        if same_dir:
            expl = (f"{metric} {word} was {lead} {value}, which contributed "
                    f"{abs(pct):.0f}% of total {metric} {word} {period}.")
        else:
            expl = (f"{value} moved against the trend, offsetting {abs(pct):.0f}% of {metric} "
                    f"{word} {period}.")
        drivers.append(Driver(
            metric=metric, driver_type="growth" if delta > 0 else "decline",
            dimension=dimension, dimension_value=value,
            contribution_to_change=round(delta, 2), contribution_pct=round(pct, 1),
            direction="positive" if delta > 0 else "negative",
            explanation=expl, confidence=_conf(pct), period=period,
        ))

    # Concentration: a single value drives most of the change.
    top_value, top_delta = ranked[0]
    top_pct = top_delta / total * 100.0
    if abs(top_pct) >= concentration_pct and (top_delta > 0) == grew:
        drivers.insert(0, Driver(
            metric=metric, driver_type="concentration", dimension=dimension,
            dimension_value=top_value, contribution_to_change=round(top_delta, 2),
            contribution_pct=round(top_pct, 1), direction="positive" if grew else "negative",
            explanation=(f"{metric} {word} is concentrated — {top_value} alone drove "
                         f"{abs(top_pct):.0f}% of the change {period}."),
            confidence=_conf(top_pct), period=period,
        ))
    return drivers


def pvm_decompose(
    metric: str,
    metric_cur: float, metric_prev: float,
    volume_cur: float, volume_prev: float,
    volume_metric: str = "Quantity",
    *,
    period: str = "YoY",
) -> Driver | None:
    """Split a metric's Δ into a volume effect (Δqty × prior price) and a rate effect
    (Δprice × current qty). Returns the dominant effect as a volume- or rate-type driver."""
    if volume_prev in (0, None) or metric_prev is None:
        return None
    price_prev = metric_prev / volume_prev
    price_cur = (metric_cur / volume_cur) if volume_cur else price_prev
    volume_effect = (volume_cur - volume_prev) * price_prev
    rate_effect = (price_cur - price_prev) * volume_cur
    total = metric_cur - metric_prev
    if abs(total) < _EPS:
        return None

    if abs(volume_effect) >= abs(rate_effect):
        dtype, eff = "volume", volume_effect
        expl = (f"{metric} {'growth' if total > 0 else 'decline'} was driven primarily by "
                f"volume ({volume_metric}), which accounts for {abs(eff / total * 100):.0f}% of the change {period}.")
    else:
        dtype, eff = "rate", rate_effect
        expl = (f"{metric} {'growth' if total > 0 else 'decline'} was driven primarily by "
                f"rate (price/value per unit), which accounts for {abs(eff / total * 100):.0f}% of the change {period}.")
    return Driver(
        metric=metric, driver_type=dtype, dimension=None, dimension_value=None,
        contribution_to_change=round(eff, 2), contribution_pct=round(eff / total * 100.0, 1),
        direction="positive" if total > 0 else "negative",
        explanation=expl, confidence=round(min(0.9, abs(eff / total)), 2), period=period,
    )


def _conf(pct: float) -> float:
    return round(min(0.95, 0.5 + abs(pct) / 200.0), 2)


# ── Runtime orchestration (I/O) ──────────────────────────────────────────────────

# A change smaller than this (|delta_pct|) has no dominant driver to explain.
_MATERIAL_PCT = 3.0
# A dimension's decomposition total must match the metric's overall Δ within this fraction,
# else the dimension is fan-unsafe / wrong-grain and is skipped (no contradictory drivers).
_CONSISTENCY_TOL = 0.20


def build_drivers(config, *, registry=None, ranking=None, model=None, findings=None,
                  time_dim: str | None = None, max_dims: int = 3,
                  metric: str | None = None) -> list[Driver]:
    """Compute drivers for a strategic metric from the semantic runtime.

    Uses the SAME canonical period comparison as the headline (time_intelligence best_time_signal),
    so drivers never contradict the figure. Gates: (1) materiality — a flat metric has no driver;
    (2) consistency — a dimension whose decomposition total diverges from the metric's Δ is
    fan-unsafe and skipped. Connector-agnostic (Python deltas over the runtime's bucketed series).

    ``metric`` — explicit override (Evidence Coverage Sprint); when omitted, defaults to the SAME
    lead-metric resolution this function has always used (byte-identical for every existing
    caller). Lets a caller compute drivers for a candidate OTHER than the headline without
    duplicating this function's decomposition logic.
    """
    metric = metric or _lead_metric(registry, ranking)
    if not metric or model is None:
        return []

    sig = _headline_signal(config, metric)
    if sig is None or sig.delta_pct is None:
        return []
    # Materiality: nothing to explain when the metric barely moved.
    if abs(sig.delta_pct) < _MATERIAL_PCT:
        return []
    period = sig.label or "YoY"                       # display label ("MoM", "YoY", …)
    period_enum = getattr(sig, "period", None)        # TimePeriod — decompose over THIS period
    ref_delta = sig.current - sig.previous
    time_dim = time_dim or sig.time_dimension or _primary_time_dim(model)
    if not time_dim or abs(ref_delta) < _EPS:
        return []

    drivers: list[Driver] = []

    # Dimension drivers — pick the consistent dimension with the clearest single contributor.
    best: list[Driver] = []
    best_clarity = 0.0
    for dim in _candidate_dims(model)[:max_dims]:
        pv = _dim_period_values(config, metric, dim, time_dim, period_enum)
        if not pv:
            continue
        dim_total = sum(c - p for c, p in pv.values())
        if not _consistent(dim_total, ref_delta):
            continue                       # fan-unsafe / wrong-grain dimension — never contradict
        ds = decompose_by_dimension(metric, dim, pv, period=period)
        if ds and abs(ds[0].contribution_pct or 0) > best_clarity:
            best, best_clarity = ds, abs(ds[0].contribution_pct or 0)
    drivers.extend(best)

    # Volume / rate driver — when the metric has a volume companion measure.
    vol = _volume_measure(ranking)
    if vol and vol != metric:
        rev_w = _metric_windows(config, metric, time_dim, period_enum)
        qty_w = _metric_windows(config, vol, time_dim, period_enum)
        if rev_w and qty_w and _consistent(rev_w[0] - rev_w[1], ref_delta):
            pvm = pvm_decompose(metric, rev_w[0], rev_w[1], qty_w[0], qty_w[1], vol, period=period)
            if pvm is not None:
                drivers.append(pvm)

    return drivers


def _consistent(dim_total: float, ref_delta: float) -> bool:
    """A dimension decomposition agrees with the metric's overall Δ (sign + magnitude)."""
    if abs(ref_delta) < _EPS:
        return False
    if (dim_total > 0) != (ref_delta > 0):
        return False
    return abs(dim_total - ref_delta) <= _CONSISTENCY_TOL * abs(ref_delta)


def _headline_signal(config, metric):
    try:
        from time_intelligence import best_time_signal
        return best_time_signal(config, metric)
    except Exception:
        return None


# ── Runtime helpers ──────────────────────────────────────────────────────────────

def _period_windows(pts: list[tuple[date, float]], metric, time_dim, period) -> tuple[float, float] | None:
    """Current/previous totals for `pts` (a daily series) over `period`, reusing the SAME window
    logic time_intelligence uses for the headline signal. Falls back to trailing-12-month (YoY)
    windows when the period is unknown — so the dimension decomposition is always computed over the
    SAME period as the headline (Phase 30.5: a MoM/QoQ/YTD headline no longer mismatches YoY windows)."""
    pts = sorted(pts)
    if len(pts) < 2:
        return None
    if period is not None:
        try:
            from time_intelligence.engine import _additive_comparison
            cmp = _additive_comparison(pts, metric, time_dim, period)
            if cmp is not None:
                return (cmp.current, cmp.previous)
        except Exception:
            pass
    d_last = pts[-1][0]
    cur_lo, prev_lo = _shift_year(d_last, -1), _shift_year(d_last, -2)
    cur = sum(v for d, v in pts if cur_lo < d <= d_last)
    prev = sum(v for d, v in pts if prev_lo < d <= cur_lo)
    return (cur, prev)


def _dim_period_values(config, metric, dim, time_dim, period=None) -> dict[str, tuple[float, float]]:
    from query_planner import OrderBy, QuerySpec, SortDir
    from runtime_query_engine import default_engine
    try:
        res = default_engine.run(config, QuerySpec(
            measures=[metric], dimensions=[dim, time_dim], time_grain="day",
            order_by=[OrderBy(field=time_dim, direction=SortDir.ASC)]))
    except Exception:
        return {}
    series: dict[str, list[tuple[date, float]]] = {}
    for r in res.rows:
        dv, lbl, val = r.get(dim), r.get(time_dim), r.get(metric)
        d = _parse_date(str(lbl)) if lbl is not None else None
        if dv is None or d is None or val is None:
            continue
        series.setdefault(str(dv), []).append((d, float(val)))
    out: dict[str, tuple[float, float]] = {}
    for dv, pts in series.items():
        w = _period_windows(pts, metric, time_dim, period)   # decompose over the headline's period
        if w is not None:
            out[dv] = w
    return out


def _metric_windows(config, metric, time_dim, period=None) -> tuple[float, float] | None:
    from query_planner import OrderBy, QuerySpec, SortDir
    from runtime_query_engine import default_engine
    try:
        res = default_engine.run(config, QuerySpec(
            measures=[metric], dimensions=[time_dim], time_grain="day",
            order_by=[OrderBy(field=time_dim, direction=SortDir.ASC)]))
    except Exception:
        return None
    pts: list[tuple[date, float]] = []
    for r in res.rows:
        lbl, val = r.get(time_dim), r.get(metric)
        d = _parse_date(str(lbl)) if lbl is not None else None
        if d is not None and val is not None:
            pts.append((d, float(val)))
    return _period_windows(pts, metric, time_dim, period)


def _lead_metric(registry, ranking) -> str | None:
    if registry is not None and getattr(registry, "lead_forecast_metric", None):
        return registry.lead_forecast_metric
    if ranking is not None:
        strat = sorted((p for p in ranking.profiles if p.tier == 1),
                       key=lambda p: (-p.importance_score, p.name))
        if strat:
            return strat[0].name
    return None


def _volume_measure(ranking) -> str | None:
    if ranking is None:
        return None
    for p in ranking.profiles:
        if getattr(getattr(p, "role", None), "value", "") == "operational_volume":
            return p.name
    return None


def _candidate_dims(model) -> list[str]:
    dims = list(getattr(model, "all_dimensions", lambda: [])())
    sliceable = [d for d in dims
                 if getattr(d, "kind", "") in ("categorical", "geographic")
                 and not getattr(d, "is_high_cardinality", False)]
    sliceable.sort(key=lambda d: (getattr(d, "cardinality", None) or 9999, getattr(d, "name", "")))
    return [d.name for d in sliceable]


def _primary_time_dim(model) -> str | None:
    try:
        from semantic_cognition_adapter.selectors import primary_time_dimension
        return primary_time_dimension(model)
    except Exception:
        tds = getattr(model, "all_time_dimensions", lambda: [])()
        return tds[0].name if tds else None


def _parse_date(s: str) -> date | None:
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        parts = s[:10].split("-")
        try:
            y = int(parts[0])
            m = int(parts[1]) if len(parts) > 1 else 1
            day = int(parts[2]) if len(parts) > 2 else 1
            return date(y, m, day)
        except (ValueError, IndexError):
            return None


def _shift_year(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)
