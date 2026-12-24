"""
Phase 35 — Entity Root Cause Intelligence · models.

Data structures for moving from metric-level explanations ("volume declined") to
entity-level ones ("USA revenue fell, Metal was the largest genre move") — and, just as
importantly, for HONESTLY refusing an entity story when the data doesn't support one.

No structure here asserts causality on its own. Causality is only emitted by the engine
when the attribution is statistically stable (see attribution.py). When it isn't, these
structures carry the honest "diffuse / churn / stasis" verdict instead.
"""
from __future__ import annotations

from dataclasses import dataclass, field


# ── 35.2 / 35.3 — entity change + attribution ──────────────────────────────────────

@dataclass
class MemberChange:
    """How one dimension member (USA, Rock, Prague) moved between two periods."""
    member: str
    prev: float
    current: float
    delta: float
    pct_change: float | None              # None when prev == 0 (new member)
    share_of_gross: float                 # |delta| / sum|delta|  — always in [0,1], stable
    share_of_net: float | None            # delta / net_delta — UNSTABLE if offsetting; may be None
    direction: str                        # improving | deteriorating | stable | new | lost

    @property
    def is_material(self) -> bool:
        return self.direction in ("improving", "deteriorating", "new", "lost")


@dataclass
class AttributionResult:
    """Entity attribution for one (metric, dimension), with an explicit stability verdict.

    `stability` is the anti-fabrication gate:
      concentrated  — a real, dominant mover → causal language is allowed
      diffuse       — movement spread thinly across many members → name facts, not a cause
      offsetting    — large gross movement nets to little → % of net is unstable, NOT reported
      below_noise   — net change is within normal variation → no causal claim at all
    """
    metric: str
    dimension: str
    prev_total: float
    current_total: float
    net_delta: float
    gross_movement: float                 # sum |delta| across members
    stability: str                        # concentrated | diffuse | offsetting | below_noise
    confidence: float                     # 0–1; low when unstable/noisy
    members: list[MemberChange] = field(default_factory=list)
    note: str = ""                        # honest, human-readable verdict

    @property
    def reports_causes(self) -> bool:
        """True only when the data supports naming entities as causes."""
        return self.stability == "concentrated"

    @property
    def top_movers(self) -> list[MemberChange]:
        return sorted(self.members, key=lambda m: abs(m.delta), reverse=True)

    def top_negative(self, n: int = 3) -> list[MemberChange]:
        return [m for m in self.top_movers if m.delta < 0][:n]

    def top_positive(self, n: int = 3) -> list[MemberChange]:
        return [m for m in self.top_movers if m.delta > 0][:n]


# ── 35.4 — causal chain ────────────────────────────────────────────────────────────

@dataclass
class EntityCause:
    """A named entity behaviour proposed as a cause — only built on stable attribution."""
    entity: str                           # "USA", "Metal"
    dimension: str                        # "Country", "Genre"
    behavior: str                         # "fell $42.84 (-33%) YoY"
    metric: str                           # "Revenue"
    contribution: str                     # how it's quantified (gross share / largest mover)
    confidence: float


@dataclass
class RootCauseChain:
    """Observation → Cause → Business impact → Confidence (35.4)."""
    observation: str
    causes: list[EntityCause] = field(default_factory=list)
    business_impact: str = ""
    confidence: float = 0.0
    evidence_sufficient: bool = True      # False → honest "insufficient evidence" chain

    def to_dict(self) -> dict:
        return {
            "observation": self.observation,
            "causes": [{"entity": c.entity, "dimension": c.dimension, "behavior": c.behavior,
                        "metric": c.metric, "contribution": c.contribution,
                        "confidence": round(c.confidence, 2)} for c in self.causes],
            "business_impact": self.business_impact,
            "confidence": round(self.confidence, 2),
            "evidence_sufficient": self.evidence_sufficient,
        }


# ── 35.6 — entity opportunity ──────────────────────────────────────────────────────

@dataclass
class EntityOpportunity:
    kind: str                             # fastest_growing | most_concentrated | most_resilient
    entity: str
    dimension: str
    evidence: str
    confidence: float


# ── 35.7 — strategic stasis ────────────────────────────────────────────────────────

@dataclass
class GrowthStasisFinding:
    periods: int
    mean: float
    cv: float                             # coefficient of variation (std/|mean|)
    net_growth_pct: float                 # first→last over the whole window
    is_stasis: bool
    headline: str
    confidence: float

    def to_dict(self) -> dict:
        return {"periods": self.periods, "mean": round(self.mean, 2), "cv": round(self.cv, 3),
                "net_growth_pct": round(self.net_growth_pct, 1), "is_stasis": self.is_stasis,
                "headline": self.headline, "confidence": round(self.confidence, 2)}


# ── top-level bundle ───────────────────────────────────────────────────────────────

@dataclass
class EntityRootCause:
    """Everything the engine concluded for one metric — the honest package."""
    metric: str
    stasis: GrowthStasisFinding | None
    attributions: list[AttributionResult] = field(default_factory=list)
    chain: RootCauseChain | None = None
    opportunities: list[EntityOpportunity] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    headline: str = ""

    def to_dict(self) -> dict:
        return {
            "metric": self.metric,
            "headline": self.headline,
            "stasis": self.stasis.to_dict() if self.stasis else None,
            "attributions": [{
                "dimension": a.dimension, "stability": a.stability,
                "net_delta": round(a.net_delta, 2), "gross_movement": round(a.gross_movement, 2),
                "confidence": round(a.confidence, 2), "note": a.note,
                "top_movers": [{"member": m.member, "delta": round(m.delta, 2),
                                "pct_change": (round(m.pct_change, 1) if m.pct_change is not None else None),
                                "share_of_gross": round(m.share_of_gross, 3),
                                "direction": m.direction} for m in a.top_movers[:5]],
            } for a in self.attributions],
            "chain": self.chain.to_dict() if self.chain else None,
            "opportunities": [{"kind": o.kind, "entity": o.entity, "dimension": o.dimension,
                               "evidence": o.evidence, "confidence": round(o.confidence, 2)}
                              for o in self.opportunities],
            "recommendations": self.recommendations,
        }
