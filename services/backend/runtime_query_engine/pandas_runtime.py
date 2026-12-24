"""
In-process execution of a :class:`QueryPlan` over a pandas DataFrame.

This is what makes an uploaded CSV a first-class citizen of the semantic runtime:
the *same* plan that compiles to Snowflake SQL is evaluated here with identical
semantics — including ratio recomposition. A file source has a single table, so no
joins are needed; the aggregation-plan tree is evaluated recursively against grouped
Series, mirroring the SQL compiler exactly (DuckDB-on-pandas in spirit, no dep).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from metric_engine.models import AggregationPlan

from query_planner.models import FilterOp, QueryPlan

_PANDAS_AGG = {
    "SUM": "sum",
    "AVG": "mean",
    "MIN": "min",
    "MAX": "max",
    "COUNT": "count",
    "COUNT_DISTINCT": "nunique",
}

_TIME_FMT = {
    "year": "%Y-01-01",
    "month": "%Y-%m-01",
    "week": "%Y-%W",
    "day": "%Y-%m-%d",
}


def execute_on_dataframe(plan: QueryPlan, df: pd.DataFrame) -> list[dict]:
    """Evaluate a single-table plan against ``df`` and return result rows."""
    work = _apply_filters(df, plan)
    # Fan-trap sub-aggregation parity: deduplicate to the fact grain before aggregating.
    # (File sources are single-table, so this is defensive — keeps both backends identical.)
    if plan.dedupe_keys:
        subset = [k.column for k in plan.dedupe_keys] + [d.column for d in plan.dimensions]
        subset = [c for c in subset if c in work.columns]
        if subset:
            work = work.drop_duplicates(subset=subset)
    dim_keys = _dimension_key_columns(work, plan)

    if not dim_keys:
        row: dict = {}
        for m in plan.measures:
            row[m.name] = _scalar(_eval_plan_scalar(m.plan, work))
        rows = [row]
    else:
        # Group on the physical columns (dim_keys values); the result-facing dimension
        # names (dim_keys keys) are reattached during row assembly, in the same order.
        grouped = work.groupby(list(dim_keys.values()), dropna=False, sort=False)
        measure_series = {m.name: _eval_plan_grouped(m.plan, grouped) for m in plan.measures}
        rows = _assemble_rows(grouped, dim_keys, measure_series, plan)

    rows = _order_and_limit(rows, plan)
    return rows


# ── filters ──────────────────────────────────────────────────────────────────────

def _apply_filters(df: pd.DataFrame, plan: QueryPlan) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)
    for f in plan.filters:
        if f.column not in df.columns:
            continue
        col = df[f.column]
        mask &= _filter_mask(col, f.op, f.value)
    return df[mask]


def _filter_mask(col: pd.Series, op: FilterOp, value):
    if op is FilterOp.EQ:
        return col == value
    if op is FilterOp.NE:
        return col != value
    if op is FilterOp.GT:
        return col > value
    if op is FilterOp.GTE:
        return col >= value
    if op is FilterOp.LT:
        return col < value
    if op is FilterOp.LTE:
        return col <= value
    if op is FilterOp.IN:
        return col.isin(list(value))
    if op is FilterOp.NOT_IN:
        return ~col.isin(list(value))
    if op is FilterOp.BETWEEN:
        return col.between(value[0], value[1])
    if op is FilterOp.CONTAINS:
        return col.astype(str).str.contains(str(value), na=False)
    return pd.Series(True, index=col.index)


# ── grouping keys (with time buckets) ────────────────────────────────────────────

def _dimension_key_columns(df: pd.DataFrame, plan: QueryPlan) -> dict[str, str]:
    """Map result-dimension name → a column in ``df`` to group on (time-bucketed if needed)."""
    keys: dict[str, str] = {}
    for d in plan.dimensions:
        if d.column not in df.columns:
            continue
        if d.is_time and d.time_grain:
            bucket_col = f"__bucket__{d.name}"
            fmt = _TIME_FMT.get(d.time_grain, "%Y-%m-01")
            df[bucket_col] = pd.to_datetime(df[d.column], errors="coerce").dt.strftime(fmt)
            keys[d.name] = bucket_col
        else:
            keys[d.name] = d.column
    return keys


# ── aggregation-plan evaluation ───────────────────────────────────────────────────

def _eval_plan_grouped(plan: AggregationPlan, grouped):
    if plan.kind == "agg":
        agg = _PANDAS_AGG.get(plan.func or "SUM", "sum")
        if plan.row_expr is not None:
            # Per-row formula → a Series aligned to the source rows, regrouped + aggregated.
            rowvals = _eval_row_expr(grouped.obj, plan.row_expr)
            return rowvals.groupby(grouped.grouper).agg(agg).astype(float)
        return grouped[plan.column].agg(agg).astype(float)
    left = _eval_plan_grouped(plan.left, grouped)
    right = _eval_plan_grouped(plan.right, grouped)
    return _combine(plan.op, left, right)


def _eval_plan_scalar(plan: AggregationPlan, df: pd.DataFrame):
    if plan.kind == "agg":
        agg = _PANDAS_AGG.get(plan.func or "SUM", "sum")
        series = (_eval_row_expr(df, plan.row_expr) if plan.row_expr is not None
                  else df[plan.column].astype(float))
        return float(getattr(series, agg)())
    left = _eval_plan_scalar(plan.left, df)
    right = _eval_plan_scalar(plan.right, df)
    return _combine(plan.op, left, right)


def _eval_row_expr(df: pd.DataFrame, expr) -> pd.Series:
    """Evaluate a row-level formula (columns + constants + +-*/) to a per-row Series."""
    if expr.kind == "col":
        return df[expr.column].astype(float)
    if expr.kind == "const":
        return pd.Series(float(expr.value), index=df.index)
    left = _eval_row_expr(df, expr.left)
    right = _eval_row_expr(df, expr.right)
    return _combine(expr.op, left, right)


def _combine(op: str, left, right):
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return left * right
    if op == "/":
        # safe divide: 0 / null denominators → NaN (mirrors SQL NULLIF)
        if hasattr(right, "replace"):
            denom = right.replace(0, np.nan)
        else:
            denom = np.nan if right == 0 else right
        return left / denom
    raise ValueError(f"unsupported op {op!r}")


# ── row assembly ──────────────────────────────────────────────────────────────────

def _assemble_rows(grouped, dim_keys, measure_series, plan) -> list[dict]:
    dim_names = list(dim_keys.keys())
    rows: list[dict] = []
    for group_key in grouped.groups.keys():
        key_tuple = group_key if isinstance(group_key, tuple) else (group_key,)
        row = {name: _scalar(val) for name, val in zip(dim_names, key_tuple)}
        for m in plan.measures:
            series = measure_series[m.name]
            row[m.name] = _scalar(series.get(group_key))
        rows.append(row)
    return rows


def _order_and_limit(rows: list[dict], plan: QueryPlan) -> list[dict]:
    for o in reversed(plan.order_by):
        rows.sort(
            key=lambda r: (r.get(o.field) is None, r.get(o.field)),
            reverse=(o.direction.value == "desc"),
        )
    if plan.limit:
        rows = rows[: plan.limit]
    return rows


def _scalar(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if hasattr(v, "item"):
        try:
            return v.item()
        except Exception:
            return v
    return v
