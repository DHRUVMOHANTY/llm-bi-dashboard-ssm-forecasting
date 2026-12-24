"""
Phase 46A/B — the StoryPlan: the persuasive arc the presentation is built FROM.

The dashboard explores, the memo explains, the presentation PERSUADES. A persuasive deck is not a
list of findings — it is an argument: Situation → Complication → Evidence → Decision → Actions. This
module models that argument as a typed plan the renderer obeys. It owns ORDER, ROLE, ARCHETYPE,
PRIORITY and RHYTHM; it owns no pixels.

One Truth (Rule 1): every beat is sourced from governed NarrativeGraph nodes / the canonical Thesis.
It carries the node ids it rests on so nothing can be invented downstream. One Idea Per Slide
(Rule 2): a StoryBeat holds exactly one headline idea plus its support — never a grab-bag.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Role(str, Enum):
    """Where a beat sits in the executive argument (the SCQA arc + its bookends)."""
    OPENING = "opening"          # the situation / thesis — what is true
    SITUATION = "situation"      # the current state, in one number
    COMPLICATION = "complication"  # the tension — why it can't be left alone
    EVIDENCE = "evidence"        # what the claim rests on
    OPPORTUNITY = "opportunity"  # the upside worth taking
    DECISION = "decision"        # the call leadership must make
    ACTION = "action"            # what happens next
    CLOSE = "close"              # the one thing to remember
    APPENDIX = "appendix"        # supporting context, deliberately last


class Archetype(str, Enum):
    """The persuasive shape a beat takes. The resolver CHOOSES this from the beat's role + node;
    a template never does (Rule 4). `render_type` is the existing frontend slide type it maps to,
    so the renderer needs no new components for the common shapes."""
    HERO = "hero"
    BIG_NUMBER = "big_number"
    COMPARISON = "comparison"
    TREND = "trend"
    EVIDENCE = "evidence"
    RISK = "risk"
    OPPORTUNITY = "opportunity"
    DECISION = "decision"
    TIMELINE = "timeline"
    MATRIX = "matrix"
    RECOMMENDATION = "recommendation"
    ROADMAP = "roadmap"
    APPENDIX = "appendix"

    @property
    def render_type(self) -> str:
        """The frontend slide `type` this archetype renders as today (honest mapping — a couple of
        archetypes fall back to the closest existing component until they get a bespoke one)."""
        return {
            Archetype.HERO: "hero",
            Archetype.BIG_NUMBER: "stat",
            Archetype.COMPARISON: "comparison",
            Archetype.TREND: "chart",
            Archetype.EVIDENCE: "insight",
            Archetype.RISK: "risk",
            Archetype.OPPORTUNITY: "opportunity",
            Archetype.DECISION: "decision",
            Archetype.TIMELINE: "timeline",
            Archetype.MATRIX: "comparison",        # fallback until a Matrix slide exists
            Archetype.RECOMMENDATION: "recommendation",
            Archetype.ROADMAP: "timeline",         # fallback until a Roadmap slide exists
            Archetype.APPENDIX: "section",
        }[self]


# Visual weight drives rhythm (Rule E): a deck should breathe — heavy beats alternate with light.
_WEIGHT: dict[Archetype, int] = {
    Archetype.HERO: 3, Archetype.BIG_NUMBER: 3, Archetype.DECISION: 3,
    Archetype.RISK: 2, Archetype.OPPORTUNITY: 2, Archetype.COMPARISON: 2, Archetype.ROADMAP: 2,
    Archetype.TREND: 2, Archetype.MATRIX: 2,
    Archetype.EVIDENCE: 1, Archetype.RECOMMENDATION: 1, Archetype.TIMELINE: 1, Archetype.APPENDIX: 1,
}


@dataclass(frozen=True)
class StoryBeat:
    """One slide-to-be: exactly one executive idea, in its persuasive shape, sourced from governance."""
    role: Role
    archetype: Archetype
    headline: str                       # the single idea, in words (governed)
    support: tuple[str, ...] = ()       # the evidence/sub-points that serve THIS idea only
    node_ids: tuple[str, ...] = ()      # the governed nodes this beat rests on (Rule 1 traceability)
    priority: float = 0.5               # 0..1 — how load-bearing in the argument
    focus: str | None = None            # the one unmistakable focal point (a number / phrase) (Rule F)

    @property
    def weight(self) -> int:
        return _WEIGHT.get(self.archetype, 1)

    @property
    def render_type(self) -> str:
        return self.archetype.render_type

    def to_dict(self) -> dict:
        return {
            "role": self.role.value,
            "archetype": self.archetype.value,
            "renderType": self.render_type,
            "headline": self.headline,
            "support": list(self.support),
            "nodeIds": list(self.node_ids),
            "priority": round(self.priority, 3),
            "focus": self.focus,
            "weight": self.weight,
        }


@dataclass(frozen=True)
class StoryPlan:
    """The full persuasive argument, ordered. The renderer walks `beats` in order; it never
    re-orders or re-sources. Empty `beats` is honest — a thin graph yields a short, true deck, never
    fabricated filler."""
    subject: str
    thesis_headline: str | None
    archetype: str | None                # the governing story archetype (growth/risk/…)
    beats: tuple[StoryBeat, ...] = ()
    # 54E: OPTIONAL, additive business-context traceability sourced ONLY from the Narrative Adapter
    # (Phase 54B). None on the default/disabled path — and then OMITTED from to_dict(), so the plan
    # and the stamped `storyPlan` block remain byte-identical. It never influences slide ordering,
    # beat selection, focal beats, archetype or rhythm; it is read-only lineage (pack, KPI,
    # relationships, business events, confidence) only.
    business_context: dict | None = None
    # 55D: OPTIONAL, additive story enrichment sourced from the Narrative Adapter (Phase 54B).
    # Scoped to the primary metric's authored KPI (same two-pass lookup as 55A/55B/55C). None on
    # the default/disabled path — OMITTED from to_dict() → byte-identical. Beat ordering, focal
    # beats, archetype, rhythm and all beat wording are never changed; enrichedFields is always [].
    story_enrichment: dict | None = None

    def node_ids(self) -> set[str]:
        ids: set[str] = set()
        for b in self.beats:
            ids.update(b.node_ids)
        return ids

    def to_dict(self) -> dict:
        out = {
            "subject": self.subject,
            "thesisHeadline": self.thesis_headline,
            "archetype": self.archetype,
            "beatCount": len(self.beats),
            "beats": [b.to_dict() for b in self.beats],
        }
        # Additive only when the adapter supplied context (feature-flag ON). Absent by default →
        # byte-identical output.
        if self.business_context is not None:
            out["businessContext"] = self.business_context
        if self.story_enrichment is not None:
            out["storyEnrichment"] = self.story_enrichment
        return out
