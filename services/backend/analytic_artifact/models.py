"""
Phase 30 — the MetricArtifact: the single analytic record per metric.

A MetricArtifact is a READ-ONLY VIEW over the already-computed bundle (ForecastResult + Figure
Registry + drivers/risks/recommendations). It performs NO forecasting of its own — it IS the one
forecast and one narrative for a metric, which every surface (dashboard, presentation, memo,
insight card, executive summary) renders instead of recomputing. This is what guarantees a metric
has exactly one forecast curve and one narrative everywhere.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from .metadata import ForecastMeta


class MetricArtifact(BaseModel):
    """One metric's canonical analytic record — the single source of truth for every surface."""
    artifact_id: str                         # stable id, e.g. "artifact-revenue"
    metric_id: str
    figure_id: str | None = None             # link to the canonical scalar Figure (Phase 29A)

    # The single forecast (series + standardized metadata) — NEVER recomputed by a surface.
    historical_series: list[float] = Field(default_factory=list)
    forecast_series: list[float] = Field(default_factory=list)
    lower: list[float] = Field(default_factory=list)
    upper: list[float] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    forecast: ForecastMeta = Field(default_factory=ForecastMeta)
    renderable: bool = False
    projected_value: float | None = None
    projected_growth_pct: float | None = None
    scenario_best: float | None = None
    scenario_worst: float | None = None

    # The single narrative + decision content for the metric (from the bundle, not recomputed).
    narrative: str = ""
    opportunities: list[str] = Field(default_factory=list)
    risks: list[dict] = Field(default_factory=list)
    recommendations: list[dict] = Field(default_factory=list)


# ── Consistency validation ────────────────────────────────────────────────────────

class SurfaceForecast(BaseModel):
    """What a surface actually rendered for a metric's forecast — extracted from its schema."""
    surface: str                              # dashboard | presentation | memo
    metric: str
    forecast_series: list[float] = Field(default_factory=list)
    horizon_days: int | None = None
    model: str | None = None
    artifact_id: str | None = None


class ForecastMismatch(BaseModel):
    metric: str
    surface: str
    field: str                                # series | horizon | model | artifact
    expected: str
    actual: str


class ConsistencyReport(BaseModel):
    """The Analytics Consistency Report for one generation — proves a metric has exactly one
    forecast/narrative across every surface, or names precisely where it diverged."""
    metrics_analyzed: list[str] = Field(default_factory=list)
    forecast_source: str = "ForecastOrchestrator (single, cached)"
    artifact_ids: dict[str, str] = Field(default_factory=dict)
    surfaces_checked: list[str] = Field(default_factory=list)
    checks: int = 0
    mismatches: list[ForecastMismatch] = Field(default_factory=list)
    passed: bool = True
    consistency_score: float = 1.0            # 1.0 − failed_checks / total_checks
