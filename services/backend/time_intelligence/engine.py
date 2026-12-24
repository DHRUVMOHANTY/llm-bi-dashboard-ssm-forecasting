"""
Time intelligence engine (Phase 22, slice 6).

Computes period-over-period comparisons (MoM/QoQ/YoY/MTD/QTD/YTD/previous) for a semantic
measure. The only SQL involved is the runtime's existing time-bucketed GROUP BY; every
delta is derived in Python over the returned series — so the result is identical across
SQLite, Postgres, Redshift, Snowflake, BigQuery, and file (pandas) sources.

  * Additive / RowExpr measures: one daily-bucketed query, then sliced/summed into windows
    (calendar buckets for MoM/QoQ; trailing-twelve-months for YoY; to-date windows for the
    *TD periods). Summing is valid because the measure is additive.
  * Non-additive ratios: a per-grain query (the engine recomposes SUM(num)/SUM(den) per
    bucket correctly); the *TD periods are skipped (a ratio can't be summed across a window).
"""

from __future__ import annotations

from datetime import date, timedelta

from data_connectors.models import ConnectionConfig
from metric_engine.models import Additivity
from query_planner import OrderBy, QuerySpec, SortDir
from runtime_query_engine import default_engine

from .models import SemanticTimeComparison, TimePeriod

_ADDITIVE_PERIODS = list(TimePeriod)
_RATIO_PERIODS = [TimePeriod.PREVIOUS_PERIOD, TimePeriod.MOM, TimePeriod.QOQ, TimePeriod.YOY]
_RATIO_GRAIN = {TimePeriod.PREVIOUS_PERIOD: "month", TimePeriod.MOM: "month",
                TimePeriod.QOQ: "quarter", TimePeriod.YOY: "year"}
# Preference order for the single headline signal. Partial-robust comparisons lead: YoY
# (trailing-twelve-months) and YTD are symmetric (latest partial period appears on both
# sides, so it cancels); MoM is granular; QoQ is most distorted by a partial latest quarter,
# so it trails. This avoids a "growing" series reading as a decline off an incomplete period.
_HEADLINE_ORDER = [TimePeriod.YOY, TimePeriod.YTD, TimePeriod.MOM,
                   TimePeriod.QOQ, TimePeriod.PREVIOUS_PERIOD]


def compute_time_intelligence(
    config: ConnectionConfig, measure: str, *,
    time_dim: str | None = None, periods: list[TimePeriod] | None = None,
) -> list[SemanticTimeComparison]:
    """All requested period comparisons for ``measure`` along a date role (default primary)."""
    from semantic_cognition_adapter.selectors import primary_time_dimension  # lazy: avoid cycle

    bundle = default_engine.get_bundle(config)
    time_dim = time_dim or primary_time_dimension(bundle.model)
    if not time_dim:
        return []
    mdef = bundle.catalog.get(measure)
    if mdef is None:
        return []
    # Only a FULLY additive measure can be summed across the daily series. Semi-additive
    # (per-unit averages, COUNT DISTINCT) and ratios must be recomputed per period instead.
    additive = mdef.additivity is Additivity.FULLY_ADDITIVE

    out: list[SemanticTimeComparison] = []
    if additive:
        pts = _fetch(config, measure, time_dim, "day")
        for p in (periods or _ADDITIVE_PERIODS):
            c = _additive_comparison(pts, measure, time_dim, p)
            if c is not None:
                out.append(c)
    else:
        for p in (periods or _RATIO_PERIODS):
            if p not in _RATIO_GRAIN:
                continue                       # to-date periods are undefined for a ratio
            c = _ratio_comparison(config, measure, time_dim, p)
            if c is not None:
                out.append(c)
    return out


def best_time_signal(
    config: ConnectionConfig, measure: str, *, time_dim: str | None = None,
) -> SemanticTimeComparison | None:
    """The single most decision-relevant comparison (YoY → QoQ → MoM → previous period)."""
    comps = {c.period: c for c in compute_time_intelligence(
        config, measure, time_dim=time_dim, periods=_HEADLINE_ORDER)}
    for p in _HEADLINE_ORDER:
        c = comps.get(p)
        if c is not None and c.delta_pct is not None:
            return c
    return None


# ── additive: windowed over a daily series ────────────────────────────────────────

def _additive_comparison(pts, measure, time_dim, period: TimePeriod) -> SemanticTimeComparison | None:
    if len(pts) < 2:
        return None
    d_last = pts[-1][0]

    if period in (TimePeriod.PREVIOUS_PERIOD, TimePeriod.MOM):
        buckets = _agg_by(pts, _month_start)
        return _from_last_two(buckets, measure, time_dim, period)
    if period is TimePeriod.QOQ:
        buckets = _agg_by(pts, _quarter_start)
        return _from_last_two(buckets, measure, time_dim, period)
    if period is TimePeriod.YOY:
        cur = _wsum(pts, _shift_year(d_last, -1), d_last)               # trailing 12 months
        prev = _wsum(pts, _shift_year(d_last, -2), _shift_year(d_last, -1))
        return _build(measure, time_dim, period, cur, prev,
                      f"{_shift_year(d_last,-1)}…{d_last}", f"{_shift_year(d_last,-2)}…{_shift_year(d_last,-1)}",
                      pts)
    # to-date periods: current window vs the same window one year earlier
    start = {TimePeriod.MTD: _month_start, TimePeriod.QTD: _quarter_start,
             TimePeriod.YTD: _year_start}[period]
    cur = _wsum_incl(pts, start(d_last), d_last)
    d_prev = _shift_year(d_last, -1)
    prev = _wsum_incl(pts, start(d_prev), d_prev)
    return _build(measure, time_dim, period, cur, prev,
                  f"{start(d_last)}…{d_last}", f"{start(d_prev)}…{d_prev}", pts)


def _from_last_two(buckets, measure, time_dim, period) -> SemanticTimeComparison | None:
    if len(buckets) < 2:
        return None
    (plabel, pval), (clabel, cval) = buckets[-2], buckets[-1]
    return _build(measure, time_dim, period, cval, pval, str(clabel), str(plabel), None, buckets)


# ── ratio: per-grain recomposed comparison ────────────────────────────────────────

def _ratio_comparison(config, measure, time_dim, period) -> SemanticTimeComparison | None:
    pts = _fetch(config, measure, time_dim, _RATIO_GRAIN[period])
    if len(pts) < 2:
        return None
    (pd, pval), (cd, cval) = pts[-2], pts[-1]
    return _build(measure, time_dim, period, cval, pval, str(cd), str(pd), None)


# ── shared assembly ───────────────────────────────────────────────────────────────

def _build(measure, time_dim, period, cur, prev, clabel, plabel,
           pts=None, buckets=None) -> SemanticTimeComparison:
    delta = cur - prev
    pct = (delta / abs(prev) * 100.0) if prev else None
    direction = "up" if delta > 0 else ("down" if delta < 0 else "flat")
    c = SemanticTimeComparison(
        metric=measure, period=period, time_dimension=time_dim,
        current=round(cur, 4), previous=round(prev, 4), delta=round(delta, 4),
        delta_pct=(round(pct, 2) if pct is not None else None),
        current_label=clabel, previous_label=plabel, direction=direction)
    c.label = c.period_label
    c.acceleration = _acceleration(period, pct, buckets)
    return c


def _acceleration(period, latest_pct, buckets) -> str | None:
    """Compare the latest period-over-period delta with the prior one (the second derivative)."""
    if buckets is None or len(buckets) < 3 or latest_pct is None:
        return None
    prev_prev, prev = buckets[-3][1], buckets[-2][1]
    prior_pct = ((prev - prev_prev) / abs(prev_prev) * 100.0) if prev_prev else None
    if prior_pct is None:
        return None
    if latest_pct >= 0 and prior_pct >= 0:
        return "accelerating" if latest_pct > prior_pct else "decelerating"
    if latest_pct < 0 and prior_pct < 0:
        return "accelerating" if latest_pct < prior_pct else "decelerating"
    return "steady"


# ── fetch + date helpers ──────────────────────────────────────────────────────────

def _fetch(config, measure, time_dim, grain) -> list[tuple[date, float]]:
    try:
        res = default_engine.run(config, QuerySpec(
            measures=[measure], dimensions=[time_dim], time_grain=grain,
            order_by=[OrderBy(field=time_dim, direction=SortDir.ASC)]))
    except Exception:
        return []
    pts: list[tuple[date, float]] = []
    for r in res.rows:
        lbl, val = r.get(time_dim), r.get(measure)
        if lbl is None or val is None:
            continue
        d = _parse_date(str(lbl))
        if d is not None:
            pts.append((d, float(val)))
    pts.sort(key=lambda x: x[0])
    return pts


def _parse_date(s: str) -> date | None:
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        # tolerate 'YYYY-MM' / 'YYYY' bucket labels
        parts = s[:10].split("-")
        try:
            y = int(parts[0])
            m = int(parts[1]) if len(parts) > 1 else 1
            day = int(parts[2]) if len(parts) > 2 else 1
            return date(y, m, day)
        except (ValueError, IndexError):
            return None


def _agg_by(pts, keyfn) -> list[tuple[date, float]]:
    acc: dict[date, float] = {}
    for d, v in pts:
        k = keyfn(d)
        acc[k] = acc.get(k, 0.0) + v
    return sorted(acc.items())


def _wsum(pts, lo: date, hi: date) -> float:           # (lo, hi]
    return sum(v for d, v in pts if lo < d <= hi)


def _wsum_incl(pts, lo: date, hi: date) -> float:      # [lo, hi]
    return sum(v for d, v in pts if lo <= d <= hi)


def _year_start(d: date) -> date:
    return date(d.year, 1, 1)


def _quarter_start(d: date) -> date:
    return date(d.year, ((d.month - 1) // 3) * 3 + 1, 1)


def _month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def _shift_year(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:                                  # Feb 29 → Feb 28
        return d.replace(year=d.year + n, day=28)
