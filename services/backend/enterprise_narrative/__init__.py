"""
Phase 26 — Enterprise Narrative & Forecast Consistency.

This package owns the single source of truth for all forecast results and
executive narrative structures consumed by every artifact surface (dashboard,
presentation, memo, studio).

Exports:
  ForecastResult          — Extended ForecastConfidence with scenario analysis fields (S1).
  ForecastOrchestrator    — Cached, deduplicated forecast call point (S1).
  orchestrator            — Module-level singleton; import this everywhere instead of
                            calling forecast_semantic directly.
  ExecutiveInsight        — Structured SCQA insight for one metric (S2).
  generate_insight        — Generate one ExecutiveInsight from a Finding.
  generate_insights       — Generate and rank all ExecutiveInsights from a Finding list.
  NarrativeAct            — One act in the 3-act arc (S3).
  NarrativeArc            — Full 3-act arc: Situation → Complication → Resolution (S3).
  build_arc               — Build a NarrativeArc from insights + archetype id (S3).
  AnalyticsBundle         — Single container of all narrative intelligence for one call (S4).
  build_analytics_bundle  — Factory: findings + archetype + forecasts → AnalyticsBundle (S4).
  ForecastNarrative       — Scenario-based prose block for one metric (S6).
  build_forecast_narrative  — Build ForecastNarrative from one ForecastResult (S6).
  build_forecast_narratives — Build ForecastNarrative for all metrics in a dict (S6).
  ConsistencyViolation    — One artifact that diverged from the bundle's archetype (S7).
  ConsistencyReport       — Result of a consistency check or enforcement run (S7).
  check_consistency       — Read-only archetype check across all session artifacts (S7).
  enforce_alignment       — Patch misaligned schemas to agree with bundle.archetype_id (S7).
"""
from .analytics_bundle import AnalyticsBundle, build_analytics_bundle
from .artifact_consistency import (
    ConsistencyMismatch,
    ConsistencyReport,
    ConsistencyViolation,
    FullConsistencyReport,
    RenderedConsistencyReport,
    RenderedMismatch,
    check_consistency,
    enforce_alignment,
    verify_consistency,
    verify_rendered_consistency,
)
from .executive_insight import ExecutiveInsight, generate_insight, generate_insights
from .forecast_narrative import (
    ForecastNarrative,
    build_forecast_narrative,
    build_forecast_narratives,
)
from .forecast_orchestrator import ForecastOrchestrator, ForecastResult, orchestrator
from .narrative_arc import NarrativeAct, NarrativeArc, build_arc

__all__ = [
    "ForecastOrchestrator",
    "ForecastResult",
    "orchestrator",
    "ExecutiveInsight",
    "generate_insight",
    "generate_insights",
    "NarrativeAct",
    "NarrativeArc",
    "build_arc",
    "AnalyticsBundle",
    "build_analytics_bundle",
    "ForecastNarrative",
    "build_forecast_narrative",
    "build_forecast_narratives",
    "ConsistencyViolation",
    "ConsistencyReport",
    "ConsistencyMismatch",
    "FullConsistencyReport",
    "RenderedConsistencyReport",
    "RenderedMismatch",
    "check_consistency",
    "enforce_alignment",
    "verify_consistency",
    "verify_rendered_consistency",
]
