"""
Suggestion — a proactive, collaborative next step the studio can offer. Deterministically
derived from the dataset's signals + the current intent. Each suggestion is APPLIED the
same way as a refinement: a controls patch (+ optional prompt suffix). The system suggests;
the user decides. No autonomous action.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class Suggestion(BaseModel):
    id: str
    label: str                                  # short call to action, e.g. "Add forecasting"
    reason: str                                 # why — grounded in the data/intent
    patch: dict[str, str] = Field(default_factory=dict)   # controls override to apply
    prompt_suffix: str | None = None            # optional text appended to the prompt
