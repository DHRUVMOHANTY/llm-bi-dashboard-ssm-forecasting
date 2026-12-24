"""
Semantic validation layer (Phase 22, slice 3).

The gate between planning and rendering: ``validate_widget`` scores a candidate widget
for join validity, fan-safety, non-emptiness, and metric + dimension quality;
``plan_validated_charts`` produces a repaired, high-quality chart set for the dashboard
builder, with a :class:`ValidationReport` for explainability. Connector-agnostic.
"""

from .dimension_quality import score_dimension, score_time_dimension
from .models import (
    QualityComponents,
    RepairKind,
    RepairStrategy,
    ValidationReport,
    WidgetValidation,
)
from .planner import plan_validated_charts
from .validator import repair_widget, validate_widget

__all__ = [
    "validate_widget",
    "repair_widget",
    "plan_validated_charts",
    "score_dimension",
    "score_time_dimension",
    "WidgetValidation",
    "ValidationReport",
    "QualityComponents",
    "RepairStrategy",
    "RepairKind",
]
