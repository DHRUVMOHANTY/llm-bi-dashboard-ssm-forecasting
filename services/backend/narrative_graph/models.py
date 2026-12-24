"""
Phase 44 — the canonical NarrativeGraph.

ONE typed truth that sits between governance and rendering. Every artifact (dashboard,
presentation, memo) renders from THIS, never from each other — so the same dataset yields a
dense exploratory dashboard, a sparse authored deck, and an evidence-heavy memo that all tell
the *same* story without copying each other's components.

This object does not COMPUTE anything. It is composed (see build.py) from the outputs the
upstream intelligence layers already produce — canonical_facts, decision_intelligence,
entity_intelligence, evidence_graph, the forecast orchestrator, executive_narrative. It is the
single shape the renderers and the perspective engine agree to speak.

Nothing here mutates: a NarrativeGraph is the frozen, canonical record of the truth. The
perspective layer reframes EMPHASIS over it; it never edits a fact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Direction(str, Enum):
    UP = "up"
    DOWN = "down"
    FLAT = "flat"


class Polarity(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


# ── Atomic nodes ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Fact:
    """A single, verifiable statement about the data. The atoms of the story."""
    id: str
    statement: str               # "Revenue is broadly stable"
    metric: str | None = None    # "Revenue"
    value: float | None = None
    unit: str | None = None      # "currency" | "count" | "percent" | None
    change_pct: float | None = None
    direction: Direction = Direction.FLAT
    polarity: Polarity = Polarity.NEUTRAL
    importance: float = 0.5      # 0..1 — how load-bearing this fact is
    confidence: float = 1.0      # 0..1


@dataclass(frozen=True)
class Driver:
    """What MOVED the headline metric — an attributed contribution."""
    id: str
    title: str                   # "Volume"
    statement: str
    contribution_pct: float | None = None
    direction: Direction = Direction.FLAT
    confidence: float = 1.0
    evidence_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Risk:
    id: str
    title: str
    statement: str
    severity: str = "moderate"   # "high" | "moderate" | "low"
    timeframe: str | None = None
    confidence: float = 1.0
    evidence_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Opportunity:
    id: str
    title: str
    statement: str
    potential: str | None = None  # qualitative, never a fabricated number
    confidence: float = 1.0
    evidence_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Forecast:
    id: str
    metric: str
    statement: str               # "Revenue is projected to decline 11% over 12 months"
    horizon: str | None = None   # "12 months"
    direction: Direction = Direction.FLAT
    projected_change_pct: float | None = None
    confidence: float = 1.0
    quality: str = "moderate"    # "high" | "moderate" | "low"


@dataclass(frozen=True)
class Implication:
    """What a fact MEANS for the business — the 'so what', not a new measurement."""
    id: str
    statement: str               # "Growth has stalled"
    polarity: Polarity = Polarity.NEUTRAL
    importance: float = 0.5
    fact_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Evidence:
    """A grounding data point a fact/decision rests on. The memo's 'why believe this'."""
    id: str
    statement: str               # "Revenue -0.3% YoY"
    metric: str | None = None
    value: float | None = None
    source: str | None = None


@dataclass(frozen=True)
class Decision:
    headline: str                # "Build secondary revenue drivers"
    rationale: str
    archetype: str | None = None  # "strategic_stagnation" | "growth_concentration" | …
    confidence: float = 1.0
    cost_of_inaction: str | None = None
    evidence_ids: tuple[str, ...] = ()


# ── Phase 45 — the executive thesis (the spine every artifact opens on) ────────────────


@dataclass(frozen=True)
class Situation:
    """Where the business stands right now — the opening frame of the thesis."""
    current_state: str           # "Revenue is broadly flat at ~$2.3M"
    trend_state: str = "stable"  # "growing" | "declining" | "stable" | "volatile"
    confidence: float = 1.0


@dataclass(frozen=True)
class Thesis:
    """The executive thesis — ONE claim with its situation, support, and consequence, composed
    (never invented) from the governed graph. It is the single narrative spine: the dashboard, the
    memo, and the presentation all open on THIS. They change *emphasis* (numbers / reasoning /
    action) via the three role-framings below; they never change the meaning. (Phase 45 Rules 3-4.)
    """
    headline: str                # the one-line claim (== graph.headline, kept identical everywhere)
    situation: Situation | None = None
    supporting_points: tuple[str, ...] = ()      # the governed facts that back the claim
    business_consequence: str | None = None      # the "so what" — why it matters
    confidence: float = 0.6
    # Role-framings — the SAME thesis told for three lead questions (Phase 45 Artifact Roles).
    what_is_happening: str | None = None         # dashboard lead — operational state, numbers first
    why_it_matters: str | None = None            # memo lead — interpretation / consequence first
    what_to_do: str | None = None                # presentation lead — the decision / action first

    def to_dict(self) -> dict:
        return {
            "headline": self.headline,
            "situation": ({"currentState": self.situation.current_state,
                           "trendState": self.situation.trend_state,
                           "confidence": round(self.situation.confidence, 3)}
                          if self.situation else None),
            "supportingPoints": list(self.supporting_points),
            "businessConsequence": self.business_consequence,
            "confidence": round(self.confidence, 3),
            "whatIsHappening": self.what_is_happening,
            "whyItMatters": self.why_it_matters,
            "whatToDo": self.what_to_do,
        }


# ── The graph ────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class NarrativeGraph:
    """The canonical story. Renderers and the perspective engine consume only this."""
    subject: str                 # the business / dataset label
    facts: tuple[Fact, ...] = ()
    drivers: tuple[Driver, ...] = ()
    risks: tuple[Risk, ...] = ()
    opportunities: tuple[Opportunity, ...] = ()
    forecasts: tuple[Forecast, ...] = ()
    implications: tuple[Implication, ...] = ()
    evidence: tuple[Evidence, ...] = ()
    decision: Decision | None = None
    # Phase 45 — the executive thesis: the canonical narrative spine all three artifacts open on.
    thesis: Thesis | None = None
    # Canonical cross-surface anchors (from executive_narrative) so every artifact opens
    # on the same headline / archetype.
    headline: str | None = None
    archetype: str | None = None

    def node_ids(self) -> set[str]:
        """Every referenceable node id — used to validate that nothing references a phantom."""
        ids: set[str] = set()
        for coll in (self.facts, self.drivers, self.risks, self.opportunities,
                     self.forecasts, self.implications, self.evidence):
            ids.update(n.id for n in coll)
        return ids
