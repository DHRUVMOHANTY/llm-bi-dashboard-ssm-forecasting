"""
Semantic validation contracts (Phase 22, slice 3).

A widget is only worth rendering if it is *analytically sound*: the metric and the
dimension share a valid, fan-safe join path; the query actually returns rows; and both
the metric and the dimension clear a business-quality bar. These contracts carry the
verdict, a 0–1 quality score, the component breakdown (for explainability), and — when a
widget fails — the repair strategy that was applied or attempted.

Pure data classes over the platform abstractions (SemanticModel / MetricProfile /
RelationshipGraph / QueryPlan / QueryResult). No connector- or dialect-specific notion.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RepairKind(str, Enum):
    NONE = "none"
    ALT_DIMENSION = "alt_dimension"      # same metric, a higher-quality reachable dimension
    ALT_METRIC = "alt_metric"            # same dimension, the next-ranked metric
    ALT_CHART = "alt_chart"              # same data, a chart type that fits the shape
    DROP = "drop"                        # no repair possible → omit the widget


class RepairStrategy(BaseModel):
    kind: RepairKind = RepairKind.NONE
    metric: str | None = None
    dimension: str | None = None
    chart_type: str | None = None
    reason: str = ""


class QualityComponents(BaseModel):
    """The 0–1 sub-scores combined into the widget quality score (explainability)."""
    metric_quality: float = 0.0          # from Slice 2 importance
    dimension_quality: float = 0.0       # business relevance of the slice-by
    join_confidence: float = 0.0         # valid + fan-safe relationship path
    result_quality: float = 0.0          # the query actually returned useful rows


class WidgetValidation(BaseModel):
    """The verdict for one candidate widget."""
    widget_type: str                     # kpi | chart | table
    metric: str
    dimension: str | None = None
    chart_type: str | None = None
    valid: bool = False
    score: float = 0.0                   # 0–1 combined quality
    issues: list[str] = Field(default_factory=list)
    components: QualityComponents = Field(default_factory=QualityComponents)
    row_count: int = 0
    repair: RepairStrategy | None = None  # set when a repair was applied (the verdict is for the repaired widget)

    def explain(self) -> str:
        """A human-readable one-liner for the validation report."""
        what = f"{self.metric}" + (f" by {self.dimension}" if self.dimension else "")
        if self.valid:
            return f"{what} — accepted (score {self.score:.2f})"
        return f"{what} — rejected: {', '.join(self.issues) or 'low quality'}"


class ValidationReport(BaseModel):
    """Per-dashboard explainability: what survived, what was repaired, what was dropped."""
    accepted: list[WidgetValidation] = Field(default_factory=list)
    repaired: list[WidgetValidation] = Field(default_factory=list)
    rejected: list[WidgetValidation] = Field(default_factory=list)
