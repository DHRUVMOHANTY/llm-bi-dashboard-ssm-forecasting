"""
Plan → SQL compiler. Turns a validated :class:`QueryPlan` into a SQLAlchemy Core
``Select``. Two safety properties hold *by construction*:

  * **Identifiers** (tables, columns) come only from the semantic model — they were
    resolved through validation, never taken from caller text.
  * **Values** (filter operands) are bound as parameters by SQLAlchemy, so there is
    no string interpolation and no injection surface.

Aggregation plans compile recursively, so ratio metrics emit ``SUM(a)/SUM(b)`` and
derived sums emit ``SUM(a)-SUM(b)`` — correct under any GROUP BY. Time-grain buckets
are dialect-aware (Postgres ``date_trunc`` / SQLite ``strftime``).
"""

from __future__ import annotations

from sqlalchemy import Float, and_, cast, column, distinct, func, literal_column, select, table
from sqlalchemy.sql import ColumnElement
from sqlalchemy.sql.selectable import Select

from metric_engine.models import AggregationPlan

from .models import FilterOp, QueryPlan, ResolvedDimension

_AGG_FUNCS = {
    "SUM": func.sum,
    "AVG": func.avg,
    "MIN": func.min,
    "MAX": func.max,
    "COUNT": func.count,
}

_ARITH = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "/": lambda a, b: cast(a, Float) / func.nullif(cast(b, Float), 0.0),  # safe divide
}


def compile_select(plan: QueryPlan, dialect: str = "sqlite") -> Select:
    """Compile a QueryPlan into a parameterized SQLAlchemy Select for ``dialect``."""
    # Fan-trap sub-aggregation (Phase 22 slice 5): when the plan must be deduplicated to the
    # fact grain before aggregating, emit a DISTINCT subquery; otherwise the flat path below.
    if plan.dedupe_keys:
        return _compile_deduped_select(plan, dialect)

    tables = _build_table_clauses(plan)

    def col(tbl: str, c: str) -> ColumnElement:
        return tables[tbl].c[c]

    # SELECT list: dimensions (possibly time-bucketed) then measures.
    select_cols: list[ColumnElement] = []
    group_cols: list[ColumnElement] = []
    label_map: dict[str, ColumnElement] = {}

    for dim in plan.dimensions:
        expr = _dimension_expr(dim, col, dialect)
        labeled = expr.label(dim.name)
        select_cols.append(labeled)
        group_cols.append(expr)
        label_map[dim.name] = labeled

    for m in plan.measures:
        expr = _compile_agg(m.plan, col).label(m.name)
        select_cols.append(expr)
        label_map[m.name] = expr

    stmt = select(*select_cols).select_from(_build_from(plan, tables, col))

    where = _compile_filters(plan, col)
    if where is not None:
        stmt = stmt.where(where)

    if group_cols:
        stmt = stmt.group_by(*group_cols)

    order_exprs = []
    for o in plan.order_by:
        target = label_map.get(o.field)
        if target is not None:
            order_exprs.append(target.desc() if o.direction.value == "desc" else target.asc())
    if order_exprs:
        stmt = stmt.order_by(*order_exprs)

    if plan.limit:
        stmt = stmt.limit(plan.limit)

    return stmt


# ── aggregation plan compilation ─────────────────────────────────────────────────

def _compile_agg(plan: AggregationPlan, col) -> ColumnElement:
    if plan.kind == "agg":
        # Calculated measure: aggregate a per-row formula (SUM(price*qty*(1-discount))).
        target = (_compile_row_expr(plan.row_expr, col) if plan.row_expr is not None
                  else col(plan.table, plan.column))
        if plan.func == "COUNT_DISTINCT":
            return func.count(distinct(target))
        fn = _AGG_FUNCS.get(plan.func or "SUM", func.sum)
        return fn(target)
    # arith node
    left = _compile_agg(plan.left, col)
    right = _compile_agg(plan.right, col)
    return _ARITH[plan.op](left, right)


def _compile_row_expr(expr, col) -> ColumnElement:
    """Compile a row-level formula (columns + constants + +-*/) to a SQL expression."""
    if expr.kind == "col":
        return cast(col(expr.table, expr.column), Float)
    if expr.kind == "const":
        return expr.value
    left = _compile_row_expr(expr.left, col)
    right = _compile_row_expr(expr.right, col)
    return _ARITH[expr.op](left, right)


# ── fan-trap sub-aggregation (symmetric aggregate) ───────────────────────────────

def _compile_deduped_select(plan: QueryPlan, dialect: str) -> Select:
    """SUM(measure) over rows deduplicated to the fact grain — the symmetric-aggregate fix
    for an additive measure double-counted by a fan-out (filter-only) join.

      SELECT dims, SUM(m) FROM (
        SELECT DISTINCT fact_pk, dims, <m row source> FROM <joins> WHERE <filters>
      ) GROUP BY dims
    """
    tables = _build_table_clauses(plan)

    def col(tbl: str, c: str) -> ColumnElement:
        return tables[tbl].c[c]

    inner_cols: list[ColumnElement] = []
    pk_labels: list[str] = []
    for i, k in enumerate(plan.dedupe_keys):
        lbl = f"_pk{i}"
        inner_cols.append(col(k.table, k.column).label(lbl))
        pk_labels.append(lbl)

    dim_labels: dict[str, str] = {}
    for i, d in enumerate(plan.dimensions):
        lbl = f"_d{i}"
        inner_cols.append(col(d.table, d.column).label(lbl))
        dim_labels[d.name] = lbl

    measure_labels: dict[str, str] = {}      # additive measures carried into the subquery
    for i, m in enumerate(plan.measures):
        if _is_count(m.plan):
            continue                          # counts aggregate over the PK, not a carried column
        lbl = f"_m{i}"
        inner_cols.append(_measure_row_source(m.plan, col).label(lbl))
        measure_labels[m.name] = lbl

    inner = select(*inner_cols).select_from(_build_from(plan, tables, col))
    where = _compile_filters(plan, col)
    if where is not None:
        inner = inner.where(where)
    sub = inner.distinct().subquery()

    select_cols: list[ColumnElement] = []
    group_cols: list[ColumnElement] = []
    label_map: dict[str, ColumnElement] = {}
    for d in plan.dimensions:
        expr = sub.c[dim_labels[d.name]]
        if d.is_time and d.time_grain:
            expr = _time_bucket(expr, d.time_grain, dialect)
        labeled = expr.label(d.name)
        select_cols.append(labeled)
        group_cols.append(expr)
        label_map[d.name] = labeled
    for m in plan.measures:
        if _is_count(m.plan):
            agg = func.count(distinct(sub.c[pk_labels[0]])) if pk_labels else func.count()
        else:
            agg = func.sum(sub.c[measure_labels[m.name]])
        labeled = agg.label(m.name)
        select_cols.append(labeled)
        label_map[m.name] = labeled

    stmt = select(*select_cols).select_from(sub)
    if group_cols:
        stmt = stmt.group_by(*group_cols)
    order_exprs = []
    for o in plan.order_by:
        target = label_map.get(o.field)
        if target is not None:
            order_exprs.append(target.desc() if o.direction.value == "desc" else target.asc())
    if order_exprs:
        stmt = stmt.order_by(*order_exprs)
    if plan.limit:
        stmt = stmt.limit(plan.limit)
    return stmt


def _measure_row_source(plan: AggregationPlan, col) -> ColumnElement:
    """The per-row value of an additive/RowExpr measure (the thing summed after dedup)."""
    if plan.kind == "agg":
        if plan.row_expr is not None:
            return _compile_row_expr(plan.row_expr, col)
        return cast(col(plan.table, plan.column), Float)
    # Additive arith (a +/- of additive parts) — recompose the per-row expression.
    left = _measure_row_source(plan.left, col)
    right = _measure_row_source(plan.right, col)
    return _ARITH[plan.op](left, right)


def _is_count(plan: AggregationPlan) -> bool:
    return plan.kind == "agg" and plan.func in ("COUNT", "COUNT_DISTINCT")


# ── dimensions / time bucketing ──────────────────────────────────────────────────

def _dimension_expr(dim: ResolvedDimension, col, dialect: str) -> ColumnElement:
    target = col(dim.table, dim.column)
    if dim.is_time and dim.time_grain:
        return _time_bucket(target, dim.time_grain, dialect)
    return target


def _time_bucket(target: ColumnElement, grain: str, dialect: str) -> ColumnElement:
    """Truncate a date to a grain — explicitly per dialect (Phase 22 slice 6 dialect safety).

    The grain is from a fixed allow-list, so the BigQuery keyword is safe to inline. Every
    delta is computed in Python over the result, so only this bucketing differs by dialect."""
    if dialect == "sqlite":
        fmt = {"year": "%Y-01-01", "month": "%Y-%m-01", "quarter": "%Y-%m-01",
               "week": "%Y-%W", "day": "%Y-%m-%d"}.get(grain, "%Y-%m-01")
        return func.strftime(fmt, target)
    if dialect == "bigquery":
        # BigQuery: DATE_TRUNC(date, MONTH) — date first, part is an unquoted keyword.
        part = {"year": "YEAR", "quarter": "QUARTER", "month": "MONTH",
                "week": "WEEK", "day": "DAY"}.get(grain, "MONTH")
        return func.date_trunc(target, literal_column(part))
    # Postgres / Redshift / Snowflake: date_trunc('month', date) — part is a string literal.
    part = {"year": "year", "quarter": "quarter", "month": "month",
            "week": "week", "day": "day"}.get(grain, "month")
    return func.date_trunc(part, target)


# ── FROM / JOIN ──────────────────────────────────────────────────────────────────

def _build_from(plan: QueryPlan, tables, col):
    frm = tables[plan.base_table]
    joined = {plan.base_table}
    for step in plan.joins:
        # A join step carries the relationship's native orientation (child→parent). The
        # *new* table to bring in is whichever endpoint isn't joined yet — so a path
        # traversed parent→child (e.g. base header → finer line table) joins correctly.
        if step.to_table not in joined:
            new = step.to_table
        elif step.from_table not in joined:
            new = step.from_table
        else:
            continue                              # both endpoints already in FROM
        onclause = col(step.from_table, step.from_column) == col(step.to_table, step.to_column)
        frm = frm.join(tables[new], onclause, isouter=True)
        joined.add(new)
    return frm


# ── filters ──────────────────────────────────────────────────────────────────────

def _compile_filters(plan: QueryPlan, col):
    clauses = []
    for f in plan.filters:
        target = col(f.table, f.column)
        clauses.append(_filter_clause(target, f.op, f.value))
    if not clauses:
        return None
    return and_(*clauses)


def _filter_clause(target, op: FilterOp, value):
    if op is FilterOp.EQ:
        return target == value
    if op is FilterOp.NE:
        return target != value
    if op is FilterOp.GT:
        return target > value
    if op is FilterOp.GTE:
        return target >= value
    if op is FilterOp.LT:
        return target < value
    if op is FilterOp.LTE:
        return target <= value
    if op is FilterOp.IN:
        return target.in_(list(value))
    if op is FilterOp.NOT_IN:
        return ~target.in_(list(value))
    if op is FilterOp.BETWEEN:
        return target.between(value[0], value[1])
    if op is FilterOp.CONTAINS:
        return target.like(f"%{value}%")
    raise ValueError(f"unsupported filter op {op!r}")


# ── lightweight table clauses (no DB reflection needed) ───────────────────────────

def _build_table_clauses(plan: QueryPlan):
    """Collect every (table, column) the plan touches and build TableClauses for them."""
    cols_by_table: dict[str, set[str]] = {}

    def note(tbl: str, c: str) -> None:
        cols_by_table.setdefault(tbl, set()).add(c)

    def walk(p: AggregationPlan) -> None:
        if p.kind == "agg":
            if p.row_expr is not None:
                for tbl, c in p.row_expr.columns():
                    note(tbl, c)
            elif p.table and p.column:
                note(p.table, p.column)
        else:
            if p.left:
                walk(p.left)
            if p.right:
                walk(p.right)

    note(plan.base_table, "*")  # ensure base table exists even if measure-less
    for m in plan.measures:
        walk(m.plan)
    for d in plan.dimensions:
        note(d.table, d.column)
    for f in plan.filters:
        note(f.table, f.column)
    for s in plan.joins:
        note(s.from_table, s.from_column)
        note(s.to_table, s.to_column)

    clauses = {}
    for tbl, cols in cols_by_table.items():
        real = [c for c in cols if c != "*"]
        clauses[tbl] = table(tbl, *[column(c) for c in sorted(real)]) if real else table(tbl)
    return clauses
