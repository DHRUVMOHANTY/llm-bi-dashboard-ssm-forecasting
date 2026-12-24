"""
Grounded refinement (Phase 21, slice 2) — the LLM copywriter.

``refine_current(session, artifact, instruction)`` rewrites an artifact's prose slots
via flan-t5 behind a :class:`GroundingContract`, validates the output (number guard),
and re-persists. The LLM only ever produces text for a known slot; it never touches
structure or figures, and offline/rejected output falls back to the original.
"""

from .models import GroundingContract, RefineResult, SlotDiff
from .refiner import refine_current
from .validate import validate_refinement

__all__ = ["refine_current", "validate_refinement", "GroundingContract", "RefineResult", "SlotDiff"]
