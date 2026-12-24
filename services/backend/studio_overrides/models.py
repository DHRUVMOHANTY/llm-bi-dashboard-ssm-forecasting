"""
Override-layer contracts (Phase 21, slice 3).

An edit is never a mutation of the generated schema — it's an :class:`OverrideOp`
appended to a per-artifact stack. The *effective* schema (what gets persisted and
rendered) is resolved fresh by replaying the base schema + the op stack. This mirrors
the frontend surface-editor pattern (override layer over generated schema) and gives a
real, reversible edit history: undo = pop the last op and re-resolve.

The LLM never produces an OverrideOp directly; ops are built deterministically by the
orchestrator (text ops carry validated prose from the grounded refiner; structural ops
carry widgets built by the existing query builders).
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class OpKind(str, Enum):
    SET_TEXT = "set_text"          # reword a top-level prose slot (title/subtitle/description)
    REMOVE_WIDGET = "remove_widget"  # drop a dashboard widget (+ its layout)
    ADD_WIDGET = "add_widget"      # append a pre-built dashboard widget
    REMOVE_SLIDE = "remove_slide"  # drop a presentation slide


class OverrideOp(BaseModel):
    kind: OpKind
    path: str | None = None        # set_text: schema key
    value: Any = None              # set_text: new text
    target_id: str | None = None   # remove_widget / remove_slide
    element: dict[str, Any] | None = None  # add_widget: full widget dict
    label: str = ""                # human description for the edit-history UI
