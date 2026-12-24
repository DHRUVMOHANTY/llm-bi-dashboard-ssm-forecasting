"""
Phase 45C — the narration contract.

Observation → Implication → Narration. These objects carry GOVERNED meaning into the voice layer;
they never compute or invent. An Observation restates a fact; an Implication is the governed
'so what' (it comes from the graph's implications / decision, not from the narrator's imagination).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    """A plain statement of something the data shows — a governed fact, in words."""
    statement: str
    polarity: str = "neutral"     # "positive" | "negative" | "neutral"
    magnitude: str = "mid"        # "tiny" | "small" | "mid" | "big" — for verb/qualifier choice
    is_lead: bool = False         # the single most load-bearing observation


@dataclass(frozen=True)
class Implication:
    """The governed 'why it matters' for an observation. Sourced from graph implications / decision —
    NEVER authored by the narrator."""
    statement: str
    polarity: str = "neutral"


@dataclass
class NarrationContext:
    """What the voice needs to avoid sounding generated: the one claim it must not parrot, and the
    metric names it must not name in every breath."""
    headline: str | None = None
    kpi_names: tuple[str, ...] = ()
    surface: str = "memo"         # "dashboard" | "memo" | "presentation"
