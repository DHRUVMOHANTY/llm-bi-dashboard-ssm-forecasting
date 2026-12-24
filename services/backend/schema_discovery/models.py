"""
Typed output of the schema discovery engine (Phase 20, slice 2).

Where the connector layer answers *"what columns and types exist?"*, discovery
answers *"what do they MEAN for analysis?"* — which columns are measures you can
sum, which are dimensions you slice by, which is the time spine, which are the
identifiers that link tables. This is the bridge from technical schema to the
business-entity semantic model built in the next slice.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class SemanticRole(str, Enum):
    """The analytical role a column plays. One role per column (the dominant one)."""
    MEASURE = "measure"          # numeric, aggregatable (revenue, qty, score)
    DIMENSION = "dimension"      # categorical slice/group-by (region, segment)
    TIME = "time"                # date/datetime spine for trends & forecasting
    IDENTIFIER = "identifier"    # row/entity key, joinable (customer_id, order_id)
    DESCRIPTIVE = "descriptive"  # free text / labels, not for aggregation (notes, name)
    BOOLEAN_FLAG = "boolean_flag"
    UNKNOWN = "unknown"


class NumericSemantic(str, Enum):
    """Finer reading of a measure's numeric nature — drives the metric engine."""
    ADDITIVE = "additive"            # safe to SUM across any dimension (revenue, units)
    AVERAGEABLE = "averageable"      # average-only (temperature, rating, age)
    RATIO = "ratio"                  # already a ratio/percentage — do NOT sum (margin %)
    IDENTIFIER_LIKE = "identifier_like"  # numeric but an ID — never aggregate
    UNKNOWN = "unknown"


class SemanticField(BaseModel):
    """A single column, semantically classified."""
    column: str
    role: SemanticRole
    normalized_type: str
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str                              # human-readable basis for the call

    # Role-specific enrichments (all optional).
    numeric_semantic: NumericSemantic | None = None      # measures only
    aggregation: str | None = None                       # SUM/AVG/COUNT/MIN/MAX (measures)
    cardinality: int | None = None                       # dimensions/identifiers (in sample)
    is_high_cardinality: bool | None = None              # dimension > ~30 distinct
    is_primary_key: bool = False                         # identifiers
    is_foreign_key: bool = False                         # identifiers referencing another table
    time_grain: str | None = None                        # time fields: day/week/month/…
    suggested_label: str | None = None                   # UI label ("Total Revenue")
    keyword_match: str | None = None                     # keyword that triggered a hint


class SemanticTableProfile(BaseModel):
    """Discovery result for one table — the semantic reading of its structure."""
    table: str
    schema_name: str | None = None
    row_count: int | None = None
    is_view: bool = False                    # SQL view (often denormalized/cartesian) — never a primary fact
    fields: list[SemanticField] = Field(default_factory=list)

    # Convenience role rollups (ordered, best-first where it matters).
    measures: list[str] = Field(default_factory=list)
    dimensions: list[str] = Field(default_factory=list)
    identifiers: list[str] = Field(default_factory=list)
    time_field: str | None = None

    # Inferred "shape" of the table within a warehouse star/snowflake schema.
    table_role: str = "unknown"              # "fact" | "dimension" | "bridge" | "unknown"
    grain_hint: str | None = None            # finest time grain present
    entity_hint: str | None = None           # best-guess business entity name (Customer, Order)

    discovery_version: str = "1.0"

    def field(self, column: str) -> SemanticField | None:
        for f in self.fields:
            if f.column == column:
                return f
        return None
