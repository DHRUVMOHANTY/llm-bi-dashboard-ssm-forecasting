"""
Narrative polarity contracts (Phase 22, slice 7).

The polarity guard ensures the *story framing* matches the *underlying signals*: a positive
metric trend can never be framed as risk unless higher-priority negative signals genuinely
dominate. :class:`PolarityAssessment` carries the verdict (positive/negative/neutral/mixed),
the importance-weighted vote, the dominant vs supporting signals, and a human-readable
reason — the explainability the spec asks for. Pure data over Finding signals.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Polarity(str, Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    MIXED = "mixed"


# Framing vocabulary per polarity (what tone the narrative may take).
_FRAMING = {
    Polarity.POSITIVE: ["growth", "opportunity", "momentum"],
    Polarity.NEGATIVE: ["decline", "risk", "pressure"],
    Polarity.MIXED: ["balanced", "watchlist", "transition"],
    Polarity.NEUTRAL: ["steady", "stable"],
}


class PolarityAssessment(BaseModel):
    polarity: Polarity
    positive_weight: float = 0.0
    negative_weight: float = 0.0
    neutral_weight: float = 0.0
    dominant_signals: list[str] = Field(default_factory=list)     # finding titles driving the verdict
    supporting_signals: list[str] = Field(default_factory=list)   # secondary, opposing or contextual
    narrative_reason: str = ""

    @property
    def framing(self) -> list[str]:
        return _FRAMING[self.polarity]

    def allows_risk_framing(self) -> bool:
        """A risk frame is only legitimate when the verdict is negative or mixed."""
        return self.polarity in (Polarity.NEGATIVE, Polarity.MIXED)

    def allows_growth_framing(self) -> bool:
        return self.polarity in (Polarity.POSITIVE, Polarity.MIXED)
