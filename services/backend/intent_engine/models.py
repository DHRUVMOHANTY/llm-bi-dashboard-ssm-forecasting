"""
Communication intent — the structured reading of a free-text generation prompt.

This is the keystone of the Communication Studio (Phase 19). A deterministic parser
turns "investor-ready growth presentation focused on profitability efficiency" into a
validated CommunicationIntent, which then drives the (also deterministic) communication
planner. The LLM never produces this — it is lexicon-extracted and fully testable.

Every populated field records the token that triggered it in `matched`, so the studio
can show *why* it read the prompt that way (and the user can correct it).
"""
from __future__ import annotations

from pydantic import BaseModel, Field

# Allowed enum vocabularies — the parser only ever emits these.
SURFACES = ("presentation", "dashboard", "memo")
AUDIENCES = ("investor", "board", "finance", "executive", "operations", "general")
ARCHETYPES = ("growth_story", "risk_alert", "turnaround", "opportunity", "steady_state")
TONES = ("executive", "analytical", "operational")
DENSITIES = ("minimal", "medium", "detailed")
TIME_FRAMINGS = ("weekly", "monthly", "quarterly", "annual")


class CommunicationIntent(BaseModel):
    """The deterministic reading of a generation prompt. Defaults are deliberate:
    a bare prompt yields a sensible executive presentation, and every non-default
    field is backed by a matched token recorded in `matched`."""

    surface: str = "presentation"            # presentation | dashboard
    audience: str = "general"                # investor | board | executive | operations | general
    archetype: str | None = None             # growth_story | risk_alert | … | None (= let data decide)
    tone: str = "executive"                  # executive | analytical | operational
    density: str = "medium"                  # minimal | medium | detailed
    focus: list[str] = Field(default_factory=list)   # focus terms, e.g. ["profitability", "apac"]
    risk_growth: str | None = None           # "growth" | "risk" | None
    time_framing: str | None = None          # weekly | monthly | quarterly | annual | None

    # Explainability — field name → the prompt token that set it.
    matched: dict[str, str] = Field(default_factory=dict)
    # Fraction of dimensions explicitly signalled by the prompt (vs left at default).
    confidence: float = 0.0
    raw_prompt: str = ""
