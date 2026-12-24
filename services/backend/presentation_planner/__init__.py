"""
Phase 46 — the Presentation Planner: governed truth → a persuasive executive argument.

The presentation engine is no longer responsible for rendering slides first. It is responsible for
deciding WHAT story persuades and in WHAT order, from the canonical NarrativeGraph + Thesis. The
StoryPlan it produces owns role, archetype, priority and rhythm; rendering is the final step.

Additive and deterministic: this plans, it does not render, and it consumes only governed nodes —
so it changes no number, no governance, no metric.
"""
from __future__ import annotations

from .models import Archetype, Role, StoryBeat, StoryPlan
from .plan import plan_story
from .wire import apply_story_plan, build_focal_stat, inject_focal_beats

__all__ = [
    "Archetype", "Role", "StoryBeat", "StoryPlan", "plan_story",
    "apply_story_plan", "build_focal_stat", "inject_focal_beats",
]
