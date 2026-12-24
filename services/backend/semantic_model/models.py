"""
The semantic model (Phase 20, slice 4) — the platform's source of truth.

This is the layer the whole product is supposed to *think in*: business
**entities** (Customer, Order, Product), typed **measures** (Revenue is additive,
Margin % is not), **dimensions** you slice by, **hierarchies** you drill, and
**derived metrics** computed from other measures. It is the analytical equivalent
of a Power BI dataset / LookML model / dbt semantic layer.

Everything above this point — cognition, narrative, forecasting, dashboards,
presentations, the studio — should ultimately bind to *these* names, not to raw
table.column strings. Built deterministically from discovery + relationship graph.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from metric_engine.models import RowExpr
from relationship_engine.models import Cardinality


class MetricType(str, Enum):
    """
    How a measure may be aggregated — the guardrail that keeps analytics honest.
    The metric_engine (next slice) deepens snapshot/rolling detection; these are
    the foundational classes the model carries.
    """
    ADDITIVE = "additive"            # SUM across every dimension (revenue, units)
    SEMI_ADDITIVE = "semi_additive"  # SUM across non-time, last/avg across time (inventory)
    NON_ADDITIVE = "non_additive"    # ratio/percent — recompute from parts, never SUM
    DERIVED = "derived"              # expression over other measures (profit, margin)


class FieldRef(BaseModel):
    """A pointer into the physical layer: which entity/table/column a node maps to."""
    entity: str
    table: str
    column: str


class Measure(BaseModel):
    name: str                        # business name ("Total Revenue")
    ref: FieldRef | None = None      # None for purely derived metrics
    aggregation: str                 # SUM / AVG / COUNT / MIN / MAX / EXPR
    metric_type: MetricType
    format_hint: str = "number"      # number | currency | percent
    expression: str | None = None    # for DERIVED: e.g. "revenue - cost"
    depends_on: list[str] = Field(default_factory=list)  # other measure names
    # For a CALCULATED measure (Revenue = UnitPrice * Quantity * (1 - Discount)): the
    # per-row formula the metric engine aggregates. Set instead of a single ref.column.
    row_expr: RowExpr | None = None
    is_calculated: bool = False      # synthesized (not a physical column) — for UI labelling
    description: str = ""


class Dimension(BaseModel):
    name: str
    ref: FieldRef
    kind: str                        # categorical | geographic | identifier | descriptive
    cardinality: int | None = None
    is_high_cardinality: bool = False


class TimeDimension(BaseModel):
    name: str
    ref: FieldRef
    grain: str | None = None         # day | week | month | quarter | year | timestamp


class Hierarchy(BaseModel):
    """A drill path of dimensions (date Y>Q>M>D, geo Country>State>City, category tree)."""
    name: str
    kind: str                        # time | geographic | categorical
    levels: list[str]                # ordered dimension/entity names, coarse → fine


class Entity(BaseModel):
    """A business object backed by one physical table."""
    name: str                        # singular business name ("Customer")
    table: str
    schema_name: str | None = None
    role: str                        # fact | dimension | bridge | unknown
    is_view: bool = False            # backed by a SQL view (denormalized) — excluded from primary-fact picks
    grain: str                       # natural grain description
    primary_key: list[str] = Field(default_factory=list)
    measures: list[Measure] = Field(default_factory=list)
    dimensions: list[Dimension] = Field(default_factory=list)
    time_dimension: TimeDimension | None = None             # primary event date
    time_dimensions: list[TimeDimension] = Field(default_factory=list)  # role-playing dates
    row_count: int | None = None


class EntityRelationship(BaseModel):
    from_entity: str
    to_entity: str
    from_column: str
    to_column: str
    cardinality: Cardinality
    is_active: bool = True


class SemanticModel(BaseModel):
    """The complete model for a connected source."""
    name: str
    entities: list[Entity] = Field(default_factory=list)
    relationships: list[EntityRelationship] = Field(default_factory=list)
    hierarchies: list[Hierarchy] = Field(default_factory=list)
    derived_metrics: list[Measure] = Field(default_factory=list)
    model_version: str = "1.0"
    # Phase 43 semantic enrichment: inferred business domain + per-column concept
    # annotations (DomainProfile.to_dict()). Plain dict so the model carries it with no
    # import dependency; read (never required) by ranking + narrative grounding.
    enrichment: dict | None = None

    # ── lookups the cognition / query layers use ─────────────────────────────────

    def entity(self, name: str) -> Entity | None:
        for e in self.entities:
            if e.name == name or e.table == name:
                return e
        return None

    def all_measures(self) -> list[Measure]:
        out: list[Measure] = [m for e in self.entities for m in e.measures]
        out.extend(self.derived_metrics)
        return out

    def measure(self, name: str) -> Measure | None:
        for m in self.all_measures():
            if m.name == name:
                return m
        return None

    def all_dimensions(self) -> list[Dimension]:
        return [d for e in self.entities for d in e.dimensions]

    def all_time_dimensions(self) -> list[TimeDimension]:
        """Every date role across the model (OrderDate, ShippedDate, RequiredDate, …)."""
        out: list[TimeDimension] = []
        for e in self.entities:
            roles = e.time_dimensions or ([e.time_dimension] if e.time_dimension else [])
            out.extend(roles)
        return out
