"""
Phase 29B.3 — the forecast-aware Recommendation (v2) model.

A v2 Recommendation answers "what should leadership do next?" and is derived ONLY from observed
intelligence — drivers, risks, forecasts and forecast confidence — never from a raw metric or a
template alone. Every recommendation carries the drivers / risks / forecasts that justify it, so
the action is auditable and forecast-aware (it names the outlook, its confidence, and the
scenario implications).

Kept in its own package so it does not collide with the Phase 27
`analysis_planner.recommendation.Recommendation` (a separate, insight-level engine).
"""
from __future__ import annotations

from pydantic import BaseModel, Field

# The five evidence-backed recommendation archetypes. Anything not reducible to one of these is,
# by policy, not emitted (no generic advice, no fabricated actions).
RecType = str  # growth | mitigation | diversification | stabilization | opportunity


class Recommendation(BaseModel):
    """One evidence-backed, forecast-aware directive for leadership.

    Fields
    ------
    title                Executive-readable headline.
    type                 One of the five recommendation archetypes.
    action               The imperative directive (what to actually do).
    rationale            Why — citing the driver/risk magnitude AND the forecast outlook + confidence.
    expected_impact      What changes if acted on — referencing the forecast / scenario bounds.
    urgency              low | moderate | high | critical.
    confidence           0–1 — how strongly the evidence supports the action.
    impact               0–1 — magnitude of the expected effect on future performance.
    score                impact × confidence — the materiality used to rank and gate.
    metric               The strategic metric the action concerns.
    supporting_drivers   Driver explanations that justify the action (explainability link).
    supporting_risks     Risk titles the action addresses or trades off against.
    supporting_forecasts Forecast clauses (outlook + confidence + scenarios) the action rests on.
    business_context     Phase 65A — additive, read-only authored context from the Narrative
                         Adapter (None when the adapter is unavailable or the metric is unauthored).
    """
    title: str
    type: RecType
    action: str
    rationale: str
    expected_impact: str = ""
    urgency: str = "moderate"
    confidence: float = 0.6
    impact: float = 0.0
    score: float = 0.0
    metric: str | None = None
    supporting_drivers: list[str] = Field(default_factory=list)
    supporting_risks: list[str] = Field(default_factory=list)
    supporting_forecasts: list[str] = Field(default_factory=list)
    business_context: dict | None = None
