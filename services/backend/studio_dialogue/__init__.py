"""
Studio dialogue manager (Phase 21, slice 1).

``classify(message, model, catalog, has_artifact, current_surface)`` → a deterministic
:class:`StudioAction`. Pure rules over the existing intent engine + semantic focus
resolver; routing/generation lives in the studio_session orchestrator.
"""

from .classifier import classify
from .models import ActionKind, StudioAction

__all__ = ["classify", "ActionKind", "StudioAction"]
