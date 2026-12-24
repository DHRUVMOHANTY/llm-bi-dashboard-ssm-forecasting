"""
Phase 30 — Analytic Artifact layer.

The single analytic record per metric: a read-only view over the bundle's one ForecastResult +
figures + drivers/risks/recommendations. Every surface renders the artifact; none recomputes.
Plus the cross-surface consistency validator and report.
"""
from .engine import (
    artifact_id_for,
    build_artifacts,
    extract_surface_forecasts,
    validate_consistency,
    verify_session_forecast_consistency,
)
from .metadata import MODEL_DISPLAY, ForecastMeta, forecast_metadata, horizon_days_of
from .models import (
    ConsistencyReport,
    ForecastMismatch,
    MetricArtifact,
    SurfaceForecast,
)

__all__ = [
    "MetricArtifact", "ForecastMeta", "ConsistencyReport", "ForecastMismatch", "SurfaceForecast",
    "build_artifacts", "validate_consistency", "extract_surface_forecasts", "artifact_id_for",
    "verify_session_forecast_consistency", "forecast_metadata", "horizon_days_of", "MODEL_DISPLAY",
]
