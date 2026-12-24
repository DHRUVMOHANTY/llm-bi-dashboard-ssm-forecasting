"""Grounded refinement contracts (Phase 21, slice 2)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GroundingContract(BaseModel):
    """
    Everything the LLM copywriter is allowed to know for one slot rewrite. It receives
    the *facts* (so it can be specific), the *current text* (to improve, not replace
    wholesale), and a *style* directive — and it must return prose for THIS slot only.
    The facts double as the allow-list for the number guard: any figure not present in
    the facts or the original text is treated as a hallucination and rejected.
    """
    kind: str                       # dashboard | presentation | memo
    slot: str                       # human label of the field (title / subtitle / summary)
    current_text: str
    style: str                      # "punchy and concise", "executive and formal", …
    facts: str                      # compact grounding string (metrics + top findings)
    max_words: int = 14


class SlotDiff(BaseModel):
    slot: str
    before: str
    after: str


class RefineResult(BaseModel):
    ok: bool
    message: str
    diffs: list[SlotDiff] = Field(default_factory=list)
    model: str | None = None        # which engine produced the text (or "fallback")
