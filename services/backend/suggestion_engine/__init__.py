"""Suggestion engine — proactive, deterministic next-step nudges from data + intent."""
from .engine import suggest
from .models import Suggestion

__all__ = ["Suggestion", "suggest"]
