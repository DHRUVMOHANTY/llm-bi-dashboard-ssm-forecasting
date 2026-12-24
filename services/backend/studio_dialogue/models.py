"""Dialogue contracts (Phase 21, slice 1)."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ActionKind(str, Enum):
    GENERATE = "generate"            # build a fresh surface
    REFOCUS = "refocus"             # change which metrics/dimensions the current surface centres on
    CHANGE_SURFACE = "change_surface"  # same story, different surface (deck ↔ dashboard ↔ memo)
    FORECAST = "forecast"           # project a measure forward
    QUESTION = "question"           # answer from findings (no new artifact)
    REFINE_TEXT = "refine_text"     # reword prose (LLM copywriter — slice 2)
    ADD_ELEMENT = "add_element"     # add a widget/slide to the current artifact (slice 3)
    REMOVE_ELEMENT = "remove_element"  # drop a widget/slide from the current artifact (slice 3)
    SWITCH = "switch"               # make an existing artifact active (no regen) (slice 4)
    PACKAGE = "package"             # generate all surfaces from one plan (slice 4)
    UNDO = "undo"                   # revert the last edit (or the last artifact)
    UNKNOWN = "unknown"


class StudioAction(BaseModel):
    """The deterministic reading of a user message — what the studio should DO."""
    kind: ActionKind
    surface: str | None = None
    focus_measures: list[str] = Field(default_factory=list)
    focus_dimensions: list[str] = Field(default_factory=list)
    time_grain: str | None = None
    archetype: str | None = None
    verbosity: str | None = None
    theme: str | None = None
    question: str | None = None
    element_type: str | None = None     # chart | kpi | table | slide | forecast (add/remove)
    rationale: str = ""
