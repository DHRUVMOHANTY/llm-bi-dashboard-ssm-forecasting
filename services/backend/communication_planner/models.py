"""
CommunicationPlan — the bridge from a CommunicationIntent to the existing deterministic
generation knobs. It introduces NO new orchestration: every field maps onto something the
current pipeline already understands (verbosity, theme, archetype, user_intent, focus).
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class CommunicationPlan(BaseModel):
    surface: str                              # presentation | dashboard → which generator
    verbosity: str                            # minimal | medium | detailed → cognition profile
    archetype_override: str | None = None     # forces narrative_planner's story, or None = data decides
    theme: str | None = None                  # theme id override (audience-driven), or None = industry default
    audience: str = "general"
    tone: str = "executive"
    focus_terms: list[str] = Field(default_factory=list)     # raw focus phrases from the prompt
    focus_columns: list[str] = Field(default_factory=list)   # dataset columns the focus resolved to
    storytelling_intensity: float = 0.6       # 0..1 → studio storytelling/cinematic hint
    user_intent: str = ""                     # synthesized natural-language brief for the LLM prompt builder
    rationale: list[str] = Field(default_factory=list)       # human "why" lines for the studio
