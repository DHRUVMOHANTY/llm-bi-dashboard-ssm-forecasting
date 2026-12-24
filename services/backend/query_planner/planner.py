"""
Query planning — turns a validated :class:`QuerySpec` into a join-resolved
:class:`QueryPlan`.

Responsibilities:
  * resolve each measure to its :class:`AggregationPlan` (ratios already recomposed);
  * pick the **base table** (the fact the measures live on);
  * find the **join path** from the base to every dimension table via the
    relationship graph (multi-table cognition: fact → dim → dim);
  * resolve filters to physical columns;
  * raise correctness **warnings** — notably fan-traps, where summing an additive
    measure across a join to a table that fans out would double-count.
"""

from __future__ import annotations

from metric_engine.models import Additivity, MetricCatalog
from relationship_engine.models import JoinStep, RelationshipGraph
from semantic_model.models import SemanticModel

from .models import (
    PlanValidationError,
    QueryPlan,
    QuerySpec,
    ResolvedDimension,
    ResolvedFilter,
    ResolvedMeasure,
)
from .validator import validate_spec


def plan_query(
    spec: QuerySpec,
    model: SemanticModel,
    catalog: MetricCatalog,
    graph: RelationshipGraph,
) -> QueryPlan:
    validate_spec(spec, model, catalog)

    measures = _resolve_measures(spec, catalog)
    dimensions = _resolve_dimensions(spec, model)

    base_table = _pick_base_table(measures, dimensions, model)
    if base_table is None:
        raise PlanValidationError(["could not determine a base table for the query"])

    filters = _resolve_filters(spec, model)
    joins, warnings = _resolve_joins(base_table, measures, dimensions, filters, graph)

    plan = QueryPlan(
        base_table=base_table,
        joins=joins,
        measures=measures,
        dimensions=dimensions,
        filters=filters,
        order_by=spec.order_by,
        limit=spec.limit,
        warnings=warnings,
    )

    # Fan-trap ENFORCEMENT (Phase 22 slice 5): detect → repair → validate, else reject.
    # Mutates `plan` (may rewrite count → COUNT(DISTINCT pk), set dedupe_keys, or set
    # fan_safe=False). The runtime refuses to execute a fan-unsafe plan, so an inflated
    # additive measure can never reach rendering.
    from fan_trap import enforce_fan_safety
    enforce_fan_safety(plan, model, graph)
    return plan


# ── resolution ───────────────────────────────────────────────────────────────────

def _resolve_measures(spec: QuerySpec, catalog: MetricCatalog) -> list[ResolvedMeasure]:
    out: list[ResolvedMeasure] = []
    for name in spec.measures:
        d = catalog.get(name)
        if d is None:  # validator already guarantees presence
            continue
        out.append(ResolvedMeasure(
            name=d.name, plan=d.plan, additivity=d.additivity, format_hint=d.format_hint,
        ))
    return out


def _resolve_dimensions(spec: QuerySpec, model: SemanticModel) -> list[ResolvedDimension]:
    dim_index = {d.name: d for d in model.all_dimensions()}
    time_index = {td.name: td for td in model.all_time_dimensions()}  # all role-playing dates
    out: list[ResolvedDimension] = []
    for name in spec.dimensions:
        if name in time_index:
            td = time_index[name]
            out.append(ResolvedDimension(
                name=name, table=td.ref.table, column=td.ref.column,
                is_time=True, time_grain=spec.time_grain or td.grain,
            ))
        elif name in dim_index:
            d = dim_index[name]
            out.append(ResolvedDimension(name=name, table=d.ref.table, column=d.ref.column))
    return out


def _pick_base_table(measures, dimensions, model: SemanticModel) -> str | None:
    # Tables the measures physically read.
    measure_tables: set[str] = set()
    for m in measures:
        measure_tables |= m.plan.tables()

    fact_tables = {e.table for e in model.entities if e.role == "fact"}
    rows_by_table = {e.table: (e.row_count or 0) for e in model.entities}
    # Prefer a fact table that the measures actually read. When a measure spans MULTIPLE tables
    # (a cross-table snowflake measure like Sales.Qty × Products.Price), the base must be the
    # most granular table — the transaction grain — so the others join N:1 (fan-safe). Picking
    # the dimension as base instead would make the fact fan out and trigger a sub-aggregation
    # that undercounts. Largest row count = the grain table; falls back to alphabetical.
    fact_candidates = [t for t in measure_tables if t in fact_tables]
    if fact_candidates:
        # largest first; ties broken alphabetically (preserves prior single-candidate behaviour).
        fact_candidates.sort(key=lambda t: (-(rows_by_table.get(t, 0)), t))
        return fact_candidates[0]
    if measure_tables:
        cands = sorted(measure_tables, key=lambda t: (-(rows_by_table.get(t, 0)), t))
        return cands[0]
    # Measure-less (dimension-only) query: base on the first dimension's table.
    if dimensions:
        return dimensions[0].table
    return None


def _resolve_joins(base_table, measures, dimensions, filters, graph: RelationshipGraph):
    needed: set[str] = set()
    for m in measures:
        needed |= m.plan.tables()
    for d in dimensions:
        needed.add(d.table)
    for f in filters:                        # join filter tables too (enables filter predicates
        needed.add(f.table)                  # on related tables — and lets fan-traps be detected)
    needed.discard(base_table)

    steps: list[JoinStep] = []
    seen: set[tuple] = set()
    warnings: list[str] = []
    for table in sorted(needed):
        path = graph.join_path(base_table, table)
        if path is None:
            warnings.append(
                f"no join path from {base_table!r} to {table!r}; results may be incomplete"
            )
            continue
        for step in path:
            key = (step.from_table, step.from_column, step.to_table, step.to_column)
            if key not in seen:
                seen.add(key)
                steps.append(step)
    return steps, warnings


def _fan_trap_warnings(joins, measures, graph: RelationshipGraph) -> list[str]:
    if not graph.fan_trap_tables:
        return []
    additive = any(m.additivity is Additivity.FULLY_ADDITIVE for m in measures)
    if not additive:
        return []
    joined_tables = {s.to_table for s in joins} | {s.from_table for s in joins}
    hit = sorted(set(graph.fan_trap_tables) & joined_tables)
    return [
        f"fan-out risk: {t!r} is on the 'one' side of multiple facts; additive measures "
        f"may double-count — use a sub-aggregate or symmetric aggregate"
        for t in hit
    ]


def _resolve_filters(spec: QuerySpec, model: SemanticModel) -> list[ResolvedFilter]:
    dim_index = {d.name: d for d in model.all_dimensions()}
    time_index = {td.name: td for td in model.all_time_dimensions()}  # all role-playing dates
    out: list[ResolvedFilter] = []
    for f in spec.filters:
        if f.field in time_index:
            ref = time_index[f.field].ref
        elif f.field in dim_index:
            ref = dim_index[f.field].ref
        else:
            continue
        out.append(ResolvedFilter(table=ref.table, column=ref.column, op=f.op, value=f.value))
    return out
