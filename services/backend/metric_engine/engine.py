"""
Metric catalog construction. Turns the semantic model's measures into
:class:`MetricDefinition`s carrying a correct :class:`AggregationPlan`.

Key behaviours:
  * **Base additive** measure  → ``SUM(table.column)``.
  * **Snapshot** measure (inventory/balance/headcount …) → semi-additive, last-over-time.
  * **Derived arithmetic** (Revenue - Cost) → an arith tree of the parts' plans; SUM
    distributes so it stays additive.
  * **Ratio** (Profit / Revenue) → non-additive, recomposed as ``agg(num)/agg(den)``
    — the correctness guarantee. Never collapses to AVG of a per-row ratio.
  * **Raw ratio column** (a stored ``margin_pct`` with no components) → non-additive
    AVG, flagged, since the parts aren't available to recompose.

All deterministic; the only parsing is over expressions *we* generated, in the strict
``"<MeasureName> <op> <MeasureName>"`` form.
"""

from __future__ import annotations

import re

from semantic_model.models import Measure, MetricType, SemanticModel

from .models import (
    AggregationPlan,
    Additivity,
    MetricCatalog,
    MetricDefinition,
    TimeIntelligence,
    TimeStrategy,
)

# Measure-name hints for snapshot (semi-additive) quantities.
_SNAPSHOT_KEYWORDS = (
    "inventory", "balance", "stock", "headcount", "level", "on_hand",
    "snapshot", "outstanding", "backlog", "open ", "active users", "aum",
)

_ADDITIVE_TIME_INTEL = [
    TimeIntelligence.PERIOD_OVER_PERIOD,
    TimeIntelligence.YEAR_OVER_YEAR,
    TimeIntelligence.YTD,
    TimeIntelligence.ROLLING_AVG,
    TimeIntelligence.RUNNING_TOTAL,
]


def build_metric_catalog(model: SemanticModel) -> MetricCatalog:
    base_by_name = {m.name: m for e in model.entities for m in e.measures}
    has_time = any(e.time_dimension for e in model.entities)

    definitions: list[MetricDefinition] = []

    # Base (physical) measures first — derived plans resolve against these.
    for measure in base_by_name.values():
        definitions.append(_define_base(measure, has_time))

    # Derived measures (Profit, Margin %, …) resolve their expression to a plan tree.
    for measure in model.derived_metrics:
        d = _define_derived(measure, base_by_name, model)
        if d is not None:
            definitions.append(d)

    return MetricCatalog(metrics=definitions)


# ── base measures ────────────────────────────────────────────────────────────────

def _define_base(measure: Measure, has_time: bool) -> MetricDefinition:
    ref = measure.ref
    table, column = (ref.table, ref.column) if ref else ("", measure.name)

    # Count measures (Phase 22 slice 6.5). A plain COUNT of records is fully additive; a
    # COUNT(DISTINCT) is semi-additive — it must not be summed across time/segments (distinct
    # customers in Jan + Feb ≠ distinct over Jan–Feb), so Time Intelligence recomputes it per
    # period instead of summing the daily series.
    if measure.aggregation in ("COUNT", "COUNT_DISTINCT"):
        additive = (Additivity.FULLY_ADDITIVE if measure.aggregation == "COUNT"
                    else Additivity.SEMI_ADDITIVE)
        return MetricDefinition(
            name=measure.name, additivity=additive,
            plan=AggregationPlan.agg(measure.aggregation, table, column),
            format_hint="number",
            time_intelligence=_ADDITIVE_TIME_INTEL if has_time else [],
            description=measure.description or "count measure")

    # Calculated measure (Revenue = SUM(price*qty*(1-discount))): aggregate the per-row
    # formula. Additive — its SUM distributes over the time/dimension grouping correctly.
    if measure.row_expr is not None:
        return MetricDefinition(
            name=measure.name, additivity=Additivity.FULLY_ADDITIVE,
            plan=AggregationPlan.agg_expr("SUM", measure.row_expr),
            format_hint=measure.format_hint,
            time_intelligence=_ADDITIVE_TIME_INTEL if has_time else [],
            description=measure.description or "calculated measure",
        )

    if measure.metric_type is MetricType.NON_ADDITIVE:
        # A stored ratio column: we can only average it (parts unavailable). Flag it.
        return MetricDefinition(
            name=measure.name, additivity=Additivity.NON_ADDITIVE,
            plan=AggregationPlan.agg("AVG", table, column),
            format_hint=measure.format_hint,
            description="stored ratio column — averaged (no components to recompose)",
        )

    if _is_snapshot(measure):
        return MetricDefinition(
            name=measure.name, additivity=Additivity.SEMI_ADDITIVE,
            plan=AggregationPlan.agg("SUM", table, column),
            format_hint=measure.format_hint,
            time_strategy=TimeStrategy.LAST,
            description="snapshot measure — sum across non-time, last across time",
        )

    # Plain additive / averageable.
    if measure.metric_type is MetricType.SEMI_ADDITIVE:
        return MetricDefinition(
            name=measure.name, additivity=Additivity.SEMI_ADDITIVE,
            plan=AggregationPlan.agg(measure.aggregation or "AVG", table, column),
            format_hint=measure.format_hint, time_strategy=TimeStrategy.AVG,
            description="intensive quantity — averaged",
        )
    return MetricDefinition(
        name=measure.name, additivity=Additivity.FULLY_ADDITIVE,
        plan=AggregationPlan.agg("SUM", table, column),
        format_hint=measure.format_hint,
        time_intelligence=_ADDITIVE_TIME_INTEL if has_time else [],
        description="additive measure",
    )


# ── derived measures ─────────────────────────────────────────────────────────────

_EXPR = re.compile(r"^\s*(.+?)\s*([+\-*/])\s*(.+?)\s*$")


def _define_derived(measure: Measure, base_by_name, model: SemanticModel) -> MetricDefinition | None:
    plan = _resolve_expression(measure.expression or "", base_by_name, model, depth=0)
    if plan is None:
        return None
    op = _top_op(measure.expression or "")
    if op == "/":
        additivity = Additivity.NON_ADDITIVE  # ratio — recomposed, never summed
        fmt = "percent" if measure.format_hint == "percent" else measure.format_hint
    else:
        additivity = Additivity.FULLY_ADDITIVE  # +/- of additive parts stays additive
        fmt = measure.format_hint
    return MetricDefinition(
        name=measure.name, additivity=additivity, plan=plan, format_hint=fmt,
        description=f"derived: {measure.expression}",
    )


def _resolve_expression(expr, base_by_name, model, depth) -> AggregationPlan | None:
    """Parse ``A op B`` (A/B are measure names) → an AggregationPlan tree."""
    if depth > 6 or not expr:
        return None
    m = _EXPR.match(expr)
    if not m:
        return _resolve_name(expr.strip(), base_by_name, model, depth)
    left = _resolve_name(m.group(1).strip(), base_by_name, model, depth + 1)
    right = _resolve_name(m.group(3).strip(), base_by_name, model, depth + 1)
    if left is None or right is None:
        return None
    return AggregationPlan.arith(m.group(2), left, right)


def _resolve_name(name, base_by_name, model, depth) -> AggregationPlan | None:
    """A name is either a base measure (→ SUM leaf) or another derived measure (→ recurse)."""
    base = base_by_name.get(name)
    # A COUNT / COUNT_DISTINCT measure (Record Count, Customer Count) must resolve to its true
    # COUNT plan — not SUM/AVG of a column — so a per-entity ratio like ARPU = Revenue / Customer
    # Count divides by the actual count. Mirrors _define_base's count branch (Phase 44D).
    if base is not None and (base.aggregation or "").upper() in ("COUNT", "COUNT_DISTINCT"):
        ref = base.ref
        table, column = (ref.table, ref.column) if ref else ("", base.name)
        return AggregationPlan.agg(base.aggregation.upper(), table, column)
    if base is not None and base.row_expr is not None:
        # Calculated input (Revenue) — aggregate its per-row formula, so Profit = Revenue −
        # Cost recomposes from the true SUM(price*qty…), not from a single column.
        return AggregationPlan.agg_expr("SUM", base.row_expr)
    if base is not None and base.ref:
        func = "SUM" if base.metric_type in (MetricType.ADDITIVE, MetricType.SEMI_ADDITIVE) else "AVG"
        return AggregationPlan.agg(func, base.ref.table, base.ref.column)
    derived = next((d for d in model.derived_metrics if d.name == name), None)
    if derived is not None:
        return _resolve_expression(derived.expression or "", base_by_name, model, depth + 1)
    return None


def _top_op(expr: str) -> str | None:
    m = _EXPR.match(expr)
    return m.group(2) if m else None


def _is_snapshot(measure: Measure) -> bool:
    low = (measure.name + " " + (measure.ref.column if measure.ref else "")).lower()
    return any(k.strip() in low for k in _SNAPSHOT_KEYWORDS)
