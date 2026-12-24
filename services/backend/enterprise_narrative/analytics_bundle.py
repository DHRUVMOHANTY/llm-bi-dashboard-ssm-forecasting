"""
Phase 26 S4 — AnalyticsBundle: single source of analytical truth for one generation call.

Produced once per generation call and shared across dashboard, presentation, and memo so
all three surfaces tell the same story — same archetype, same insights, same arc. No
surface recomputes its own narrative independently.

Usage:
  from enterprise_narrative import build_analytics_bundle, AnalyticsBundle

  bundle = build_analytics_bundle(findings, archetype_id, forecasts=forecasts)
  # bundle.arc        → 3-act NarrativeArc (S3)
  # bundle.insights   → ranked list[ExecutiveInsight] (S2)
  # bundle.archetype_id → single archetype for all surfaces
  # bundle.forecasts  → dict[metric, ForecastResult] (S1)

Builders that receive a bundle must adapt format, not content — they render the story the
bundle defines, not their own independently derived version.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from .executive_insight import ExecutiveInsight
from .narrative_arc import NarrativeArc


# ── Model ─────────────────────────────────────────────────────────────────────

class AnalyticsBundle(BaseModel):
    """Container for all narrative intelligence produced in one generation call.

    Fields
    ------
    archetype_id        The single story archetype for this bundle — all surfaces use it.
    findings            Raw duck-typed findings (narrative_planner.Finding or FindingDTO).
    insights            Ranked list[ExecutiveInsight] derived from findings (S2 output).
    arc                 3-act NarrativeArc routing insights to Situation/Complication/Resolution (S3).
    forecasts           dict[metric_name, ForecastResult] from ForecastOrchestrator (S1).
    forecast_narratives dict[metric_name, ForecastNarrative] scenario prose per metric (S6).
    quality             Optional DashboardQualityScore — carried for consumer use, not recomputed.
    source_name         Data source identifier for explainability and debugging.
    generated_at        ISO-8601 UTC timestamp of when the bundle was created.
    """
    archetype_id: str
    # Phase 30.6: identity — every surface built from this bundle stamps these, so a dashboard,
    # presentation and memo from the same dataset provably share one dataset_id + bundle_id
    # (and cross-dataset contamination is detectable/rejectable).
    bundle_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    dataset_id: str = ""
    findings: list = Field(default_factory=list)               # list[Finding | FindingDTO]
    insights: list[ExecutiveInsight] = Field(default_factory=list)
    arc: NarrativeArc
    forecasts: dict[str, Any] = Field(default_factory=dict)    # metric → ForecastResult
    forecast_narratives: dict[str, Any] = Field(default_factory=dict)  # metric → ForecastNarrative
    figures: Any | None = None                                 # FigureRegistry — canonical board figures (Phase 29A)
    drivers: list = Field(default_factory=list)                # list[Driver] — causal contribution-to-change (Phase 29B.1)
    risks: list = Field(default_factory=list)                  # list[Risk] — evidence-backed threats to future perf (Phase 29B.2)
    recommendations_v2: list = Field(default_factory=list)     # list[Recommendation] — forecast-aware actions (Phase 29B.3)
    artifacts: dict = Field(default_factory=dict)              # dict[metric, MetricArtifact] — single analytic record (Phase 30)
    insight_graph: Any | None = None                           # InsightGraph — one authoritative narrative (Phase 31)
    quality: Any | None = None                                 # DashboardQualityScore | None
    source_name: str = ""
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


# ── Factory ───────────────────────────────────────────────────────────────────

def build_analytics_bundle(
    findings: list,
    archetype_id: str,
    forecasts: dict | None = None,
    *,
    ranking: Any | None = None,
    polarity_assessment: Any | None = None,
    quality: Any | None = None,
    source_name: str = "",
    archetype_title: str | None = None,
) -> AnalyticsBundle:
    """Build an AnalyticsBundle from raw findings, an archetype id, and optional forecasts.

    Internally calls generate_insights() (S2) and build_arc() (S3) — callers never call
    those directly when a bundle is needed.

    Args:
        findings:            Duck-typed list of Finding / FindingDTO from the planner or
                             semantic cognition adapter.
        archetype_id:        growth_story | risk_alert | turnaround | opportunity | steady_state.
                             Drives insight routing and arc structure.
        forecasts:           dict[metric, ForecastResult] from ForecastOrchestrator. Passed
                             to generate_insights so forecast findings are enriched correctly.
        ranking:             MetricRanking from metric_intelligence (optional). Enriches
                             insight categories with metric role awareness.
        polarity_assessment: PolarityAssessment from narrative_polarity (optional). Carried
                             into insight generation for polarity-guarded scoring.
        quality:             DashboardQualityScore produced by the dashboard builder (optional).
                             Carried as-is so the consistency gate (S7) can read it.
        source_name:         Human-readable data source name for explainability.
        archetype_title:     Override the deck title in the NarrativeArc (e.g. "Q1 Review").

    Returns:
        AnalyticsBundle with insights and arc computed from the same findings, ensuring
        all three components (insights, arc, forecasts) are internally consistent.
    """
    from .executive_insight import generate_insights
    from .forecast_narrative import build_forecast_narratives
    from .narrative_arc import build_arc

    forecasts = forecasts or {}

    # Phase 40 — resolve the canonical facts ONCE (the same YoY the board figures use) and have
    # the Executive Insight engine consume them, so no insight can recompute a metric's direction
    # or magnitude. This is the fix for Root Cause #1 (the SCQA path producing "+30.8% gain"
    # while the canonical YoY is −0.3%).
    from canonical_facts import build_canonical_store
    facts = build_canonical_store(findings, forecasts=forecasts, ranking=ranking)

    insights = generate_insights(
        findings,
        forecasts=forecasts,
        ranking=ranking,
        polarity_assessment=polarity_assessment,
        archetype_id=archetype_id,   # S5: prose tone matches deck archetype
        facts=facts,
    )
    arc = build_arc(insights, archetype_id, archetype_title=archetype_title)
    # S6: scenario prose per metric — built once, shared across all surfaces
    forecast_narratives = build_forecast_narratives(forecasts, archetype_id=archetype_id)

    return AnalyticsBundle(
        archetype_id=archetype_id,
        findings=findings,
        insights=insights,
        arc=arc,
        forecasts=forecasts,
        forecast_narratives=forecast_narratives,
        quality=quality,
        source_name=source_name,
    )
