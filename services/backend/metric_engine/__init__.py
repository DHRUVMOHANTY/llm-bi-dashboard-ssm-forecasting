"""
Metric intelligence engine (Phase 20, slice 5).

``build_metric_catalog(model)`` produces the :class:`MetricCatalog` — every metric's
correct :class:`AggregationPlan`, including ratio recomposition and snapshot handling
— which the safe query planner compiles into SQL.
"""

from .engine import build_metric_catalog
from .models import (
    Additivity,
    AggregationPlan,
    MetricCatalog,
    MetricDefinition,
    RowExpr,
    TimeIntelligence,
    TimeStrategy,
)

__all__ = [
    "build_metric_catalog",
    "MetricCatalog",
    "MetricDefinition",
    "AggregationPlan",
    "RowExpr",
    "Additivity",
    "TimeStrategy",
    "TimeIntelligence",
]
