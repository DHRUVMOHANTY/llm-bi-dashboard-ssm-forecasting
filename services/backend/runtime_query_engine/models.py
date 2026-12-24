"""
Runtime query result contracts (Phase 20, slice 7).

A :class:`QueryResult` is the shaped, presentation-ready answer to a QuerySpec —
typed columns (so the frontend knows what's a measure vs a dimension and how to
format it), rows, the SQL that ran (for SQL sources), timing, and whether it came
from cache. This is the object cognition/dashboards/presentations consume.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from data_connectors.models import SourceDescriptor
from metric_engine.models import MetricCatalog
from relationship_engine.models import RelationshipGraph
from semantic_model.models import SemanticModel


@dataclass
class ModelBundle:
    """The cached, fully-built semantic context for one source."""
    source: SourceDescriptor
    model: SemanticModel
    catalog: MetricCatalog
    graph: RelationshipGraph


class ResultColumn(BaseModel):
    name: str
    role: str            # "measure" | "dimension"
    format_hint: str = "number"


class QueryResult(BaseModel):
    columns: list[ResultColumn] = Field(default_factory=list)
    rows: list[dict] = Field(default_factory=list)
    row_count: int = 0
    sql: str | None = None
    warnings: list[str] = Field(default_factory=list)
    timing_ms: float = 0.0
    cache_hit: bool = False
    # Fan-trap diagnostics (Phase 22 slice 5): {fan_trap_detected, repair_applied,
    # repair_strategy, confidence} — present when a fan-out was detected/repaired.
    fan_assessment: dict | None = None
