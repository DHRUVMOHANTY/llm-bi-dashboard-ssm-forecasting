"""
Phase 45C — the Executive Narrator: the final narration layer.

The platform's intelligence is already built (governed facts → NarrativeGraph → canonical Thesis).
This package changes only how that intelligence is EXPRESSED — turning grounded BI prose into
narration that reads like an experienced analyst explaining the business. It invents nothing: every
sentence is a re-voicing of a governed statement, numbers preserved verbatim.

Deterministic by default (ExecutiveVoice); a Claude-backed voice slots in behind the same fact +
quality gates when ANTHROPIC_API_KEY is present (dormant otherwise).
"""
from __future__ import annotations

from .elevate import elevate
from .models import Implication, NarrationContext, Observation
from .narrate import narrate, revoice_block, revoice_line
from .quality import QualityReport, lint, passes
from .voice import ExecutiveVoice

__all__ = [
    "Observation", "Implication", "NarrationContext",
    "narrate", "revoice_block", "revoice_line",
    "lint", "passes", "QualityReport", "ExecutiveVoice", "elevate",
]
