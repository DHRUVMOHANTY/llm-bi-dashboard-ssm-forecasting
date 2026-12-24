"""
Safe query planner contracts (Phase 20, slice 6).

A :class:`QuerySpec` is the *only* way to ask for data: it references semantic-model
**names** (measures, dimensions), never raw SQL. The planner validates it against the
model, resolves joins and aggregation, and emits a :class:`QueryPlan` the compiler
turns into a parameterized statement. There is deliberately no path for free-text SQL
or LLM-authored SQL to reach the database — the model is the allow-list.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from metric_engine.models import Additivity, AggregationPlan
from relationship_engine.models import JoinStep


class FilterOp(str, Enum):
    EQ = "eq"
    NE = "ne"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    IN = "in"
    NOT_IN = "not_in"
    BETWEEN = "between"
    CONTAINS = "contains"


class Filter(BaseModel):
    field: str                       # dimension or time-dimension business name
    op: FilterOp
    value: object                    # scalar, or list for IN/BETWEEN


class SortDir(str, Enum):
    ASC = "asc"
    DESC = "desc"


class OrderBy(BaseModel):
    field: str                       # a requested measure or dimension name
    direction: SortDir = SortDir.DESC


class QuerySpec(BaseModel):
    """A semantic analytical request — the input to the planner."""
    measures: list[str] = Field(default_factory=list)
    dimensions: list[str] = Field(default_factory=list)
    filters: list[Filter] = Field(default_factory=list)
    time_grain: str | None = None    # day | week | month | quarter | year
    order_by: list[OrderBy] = Field(default_factory=list)
    limit: int | None = None


# ── resolved (validated) shapes ──────────────────────────────────────────────────

class ResolvedMeasure(BaseModel):
    name: str
    plan: AggregationPlan
    additivity: Additivity
    format_hint: str = "number"


class ResolvedDimension(BaseModel):
    name: str
    table: str
    column: str
    is_time: bool = False
    time_grain: str | None = None


class ResolvedFilter(BaseModel):
    table: str
    column: str
    op: FilterOp
    value: object


class ColumnRef(BaseModel):
    """A physical (table, column) pointer — e.g. the fact primary key for deduplication."""
    table: str
    column: str


class QueryPlan(BaseModel):
    """Validated, join-resolved plan. The compiler's input; safe by construction."""
    base_table: str
    joins: list[JoinStep] = Field(default_factory=list)
    measures: list[ResolvedMeasure] = Field(default_factory=list)
    dimensions: list[ResolvedDimension] = Field(default_factory=list)
    filters: list[ResolvedFilter] = Field(default_factory=list)
    order_by: list[OrderBy] = Field(default_factory=list)
    limit: int | None = None
    warnings: list[str] = Field(default_factory=list)

    # ── fan-trap enforcement (Phase 22 slice 5) ──────────────────────────────────
    # A plan is fan_safe when no additive/RowExpr/count measure can double-count across a
    # join. When False, the runtime refuses to execute it (no inflated numbers ever render).
    fan_safe: bool = True
    # When a fan-out is *repairable* by sub-aggregation, these are the fact PK columns the
    # rowset is deduplicated to before aggregating (the symmetric-aggregate fix).
    dedupe_keys: list[ColumnRef] = Field(default_factory=list)
    # Structured diagnostics: {fan_trap_detected, repair_applied, repair_strategy, confidence}.
    fan_assessment: dict | None = None


class PlanValidationError(Exception):
    """Raised when a QuerySpec references unknown names or is internally inconsistent."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))
