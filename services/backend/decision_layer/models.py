"""
Phase 29B.4 — Decision-First Consumption models.

This layer RENDERS existing intelligence (Figure Registry, Drivers, Risks, Recommendations v2,
Forecasts, Narrative Arc). It creates NO new drivers / risks / recommendations / forecasts — it
re-states what the intelligence layer already decided so an executive sees conclusions first.

The DecisionLayer is a single canonical schema block attached by every surface (dashboard, memo,
presentation). The frontend renders it decision-first, demoting KPIs to supporting evidence.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class ExecutiveBriefing(BaseModel):
    """The top-of-surface briefing: what happened and why it matters, in ≤5 bullets.

    Never a KPI restatement — each takeaway is a conclusion drawn from the drivers / risks /
    recommendations / forecast, not a bare metric value.
    """
    summary: str = ""
    key_takeaways: list[str] = Field(default_factory=list)   # ≤5, each: what happened + why it matters
    confidence: float = 0.0


class DecisionLayer(BaseModel):
    """The ordered decision-first projection of the bundle, surface-agnostic.

    `fallback` is set only when there are no drivers, risks AND recommendations — a stable
    business with nothing material to say. `empty_messages` carries the per-section honest
    placeholders ("No material risks identified.") so no surface fabricates content.
    """
    briefing: ExecutiveBriefing = Field(default_factory=ExecutiveBriefing)
    drivers: list[dict] = Field(default_factory=list)
    risks: list[dict] = Field(default_factory=list)
    recommendations: list[dict] = Field(default_factory=list)
    forecast_outlook: dict | None = None
    fallback: str | None = None
    empty_messages: dict[str, str] = Field(default_factory=dict)
    order: list[str] = Field(default_factory=lambda: [
        "briefing", "drivers", "risks", "recommendations", "forecast"])
