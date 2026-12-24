"""
Phase 31 — Executive Narrative Intelligence models.

The InsightGraph is the single authoritative narrative structure. It is a pure INTERPRETATION
layer over the existing AnalyticsBundle (figures, drivers, risks, recommendations, forecasts) —
it creates NO new analytics. Every surface (dashboard, presentation, memo, chat) consumes the
same graph so there is one story, reasoned once.

Discipline: describe BEHAVIOR and MEANING, never raw values. "Revenue = $3.2M" is banned;
"Revenue growth remains positive but momentum is slowing" is the bar.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class BusinessSignal(BaseModel):
    """S1 — a metric translated into business BEHAVIOR (never a raw value)."""
    metric: str
    direction: str = "neutral"          # positive | negative | neutral
    trend: str = "flat"                 # rising | declining | flat
    momentum: str | None = None         # accelerating | slowing | steady
    accelerating: bool = False
    decelerating: bool = False
    volatility: str | None = None       # stable | volatile
    seasonality: str | None = None      # only when observable (else None — never fabricated)
    anomaly: bool = False
    forecast_growth: float | None = None
    confidence: float = 0.0
    behavior: str = ""                  # the behavior sentence shown to a human
    # retained raw inputs (for downstream reasoning / the depth audit) — not rendered directly
    delta_pct: float | None = None


class RelationshipObservation(BaseModel):
    """S2 — cross-metric reasoning. Data-derived, never generic."""
    metrics: list[str] = Field(default_factory=list)
    kind: str = ""                      # monetization | aov_decline | margin_sacrifice | …
    observation: str = ""               # what the two metrics did
    implication: str = ""               # what it MEANS for the business
    confidence: float = 0.0


class Opportunity(BaseModel):
    """S3 — an evidence-backed growth opportunity (never generic advice)."""
    title: str
    rationale: str = ""
    expected_impact: str = ""
    confidence: float = 0.0
    evidence: list[str] = Field(default_factory=list)


class ExecutiveNarrative(BaseModel):
    """S5 — meaning-first executive summary: Observation → Driver → Implication → Action.
    Never opens with a KPI value."""
    lead: str = ""                      # the opening line — meaning, not a number
    paragraphs: list[str] = Field(default_factory=list)


class DepthAudit(BaseModel):
    """S8 — analytical-depth classification of every insight in the graph."""
    descriptive_count: int = 0
    diagnostic_count: int = 0
    predictive_count: int = 0
    prescriptive_count: int = 0
    items: list[dict] = Field(default_factory=list)   # {text, class, source}

    @property
    def total(self) -> int:
        return (self.descriptive_count + self.diagnostic_count
                + self.predictive_count + self.prescriptive_count)

    @property
    def depth_score(self) -> float:
        """Share of insight that goes beyond mere description (diagnostic+predictive+prescriptive)."""
        t = self.total
        return round((t - self.descriptive_count) / t, 3) if t else 0.0


class InsightGraph(BaseModel):
    """S4 — the one authoritative narrative structure consumed by every surface."""
    observations: list[BusinessSignal] = Field(default_factory=list)
    relationships: list[RelationshipObservation] = Field(default_factory=list)
    drivers: list[dict] = Field(default_factory=list)
    risks: list[dict] = Field(default_factory=list)
    opportunities: list[Opportunity] = Field(default_factory=list)
    forecasts: list[dict] = Field(default_factory=list)
    recommendations: list[dict] = Field(default_factory=list)
    executive_narrative: ExecutiveNarrative = Field(default_factory=ExecutiveNarrative)
    depth: DepthAudit = Field(default_factory=DepthAudit)
    archetype: str = "steady_state"

    # Phase 32 — Strategic Intelligence Layer
    # Populated by build_insight_graph() after the base graph is assembled.
    # Compound risks are merged into `risks` (sorted by strategic_score descending)
    # so that memo_prose and slide_intel see them without knowing about this layer.
    dependencies: list[dict] = Field(default_factory=list)      # Dependency.to_dict()
    compound_risks: list[dict] = Field(default_factory=list)    # CompoundRisk.to_dict()
    driver_durability: list[dict] = Field(default_factory=list) # DriverDurability.to_dict()
    decision: dict | None = None                                 # DecisionRequired.to_dict()
