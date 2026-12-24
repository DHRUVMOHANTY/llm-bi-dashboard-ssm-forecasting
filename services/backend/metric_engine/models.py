"""
Metric intelligence contracts (Phase 20, slice 5).

Where the semantic model says *what a measure is*, the metric engine says *how to
compute it correctly under any grouping* — encoded as an :class:`AggregationPlan`
tree the query planner compiles to SQL.

The cornerstone is **ratio recomposition**: a ratio like Margin % must be computed
as ``SUM(profit) / SUM(revenue)`` per group, never as ``AVG(margin_pct)``. Averaging
a ratio is the single most common BI correctness bug; encoding the recomposition in
the plan makes it impossible to get wrong downstream. (dbt/Cube/LookML all model
measures this way for exactly this reason.)
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Additivity(str, Enum):
    """Across which dimensions a measure may be SUMmed."""
    FULLY_ADDITIVE = "fully_additive"    # SUM across every dimension
    SEMI_ADDITIVE = "semi_additive"      # SUM across non-time, last/avg across time
    NON_ADDITIVE = "non_additive"        # never SUM — recompute from parts


class TimeStrategy(str, Enum):
    """How a semi-additive (snapshot) measure collapses across the time dimension."""
    LAST = "last"      # closing balance / inventory level
    FIRST = "first"
    AVG = "avg"


class TimeIntelligence(str, Enum):
    """Derived time variants a measure can offer (DAX/Cube style)."""
    PERIOD_OVER_PERIOD = "period_over_period"
    YEAR_OVER_YEAR = "year_over_year"
    MONTH_OVER_MONTH = "month_over_month"
    YTD = "ytd"
    ROLLING_AVG = "rolling_avg"
    RUNNING_TOTAL = "running_total"


class RowExpr(BaseModel):
    """
    A **row-level** arithmetic expression over columns of one table, evaluated *before*
    aggregation. This is what lets a calculated measure aggregate a per-row formula —
    ``SUM(UnitPrice * Quantity * (1 - Discount))`` — instead of a single column. A bare
    ``agg`` leaf can't express that (sum-of-products ≠ product-of-sums), so the row
    formula lives here and the aggregate wraps the compiled expression.
    """
    kind: str                                 # "col" | "const" | "binop"
    table: str | None = None
    column: str | None = None
    value: float | None = None
    op: str | None = None                     # + | - | * | /
    left: "RowExpr | None" = None
    right: "RowExpr | None" = None

    @classmethod
    def col(cls, table: str, column: str) -> "RowExpr":
        return cls(kind="col", table=table, column=column)

    @classmethod
    def const(cls, value: float) -> "RowExpr":
        return cls(kind="const", value=value)

    @classmethod
    def binop(cls, op: str, left: "RowExpr", right: "RowExpr") -> "RowExpr":
        return cls(kind="binop", op=op, left=left, right=right)

    def columns(self) -> set[tuple[str, str]]:
        """Every (table, column) this expression reads."""
        if self.kind == "col":
            return {(self.table, self.column)} if self.table and self.column else set()
        out: set[tuple[str, str]] = set()
        if self.left:
            out |= self.left.columns()
        if self.right:
            out |= self.right.columns()
        return out


class AggregationPlan(BaseModel):
    """
    A recursive expression the compiler turns into a SQL aggregate.

    * kind="agg":   ``func`` over ``table.column`` (e.g. SUM(orders.revenue)), or, when
      ``row_expr`` is set, ``func`` over a per-row formula (SUM(price*qty*(1-discount))).
    * kind="arith": binary ``op`` over two sub-plans — this is how derived measures
      (Revenue - Cost) and ratios (Profit / Revenue) stay correct: SUM distributes
      over +/- across additive parts, and division is applied to already-aggregated
      numerator/denominator.
    """
    kind: str                                 # "agg" | "arith"
    # agg leaf
    func: str | None = None                   # SUM | AVG | COUNT | MIN | MAX | COUNT_DISTINCT
    table: str | None = None
    column: str | None = None
    row_expr: "RowExpr | None" = None         # when set, aggregate this per-row formula
    # arith node
    op: str | None = None                     # + | - | * | /
    left: "AggregationPlan | None" = None
    right: "AggregationPlan | None" = None

    @classmethod
    def agg(cls, func: str, table: str, column: str) -> "AggregationPlan":
        return cls(kind="agg", func=func, table=table, column=column)

    @classmethod
    def agg_expr(cls, func: str, row_expr: "RowExpr") -> "AggregationPlan":
        """An aggregate over a per-row formula (e.g. SUM of price*qty*(1-discount))."""
        return cls(kind="agg", func=func, row_expr=row_expr)

    @classmethod
    def arith(cls, op: str, left: "AggregationPlan", right: "AggregationPlan") -> "AggregationPlan":
        return cls(kind="arith", op=op, left=left, right=right)

    def tables(self) -> set[str]:
        """Physical tables this plan reads — the planner uses it to resolve joins."""
        if self.kind == "agg":
            if self.row_expr is not None:
                return {t for t, _ in self.row_expr.columns()}
            return {self.table} if self.table else set()
        out: set[str] = set()
        if self.left:
            out |= self.left.tables()
        if self.right:
            out |= self.right.tables()
        return out


class MetricDefinition(BaseModel):
    name: str
    additivity: Additivity
    plan: AggregationPlan
    format_hint: str = "number"
    time_strategy: TimeStrategy | None = None        # semi-additive only
    time_intelligence: list[TimeIntelligence] = Field(default_factory=list)
    description: str = ""


class MetricCatalog(BaseModel):
    """All computable metrics for a semantic model, keyed by business name."""
    metrics: list[MetricDefinition] = Field(default_factory=list)
    catalog_version: str = "1.0"

    def get(self, name: str) -> MetricDefinition | None:
        for m in self.metrics:
            if m.name == name:
                return m
        return None

    def names(self) -> list[str]:
        return [m.name for m in self.metrics]


RowExpr.model_rebuild()
AggregationPlan.model_rebuild()
