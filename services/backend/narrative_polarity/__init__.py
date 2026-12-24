"""
Narrative polarity guard (Phase 22, slice 7).

``classify_polarity(findings)`` returns an importance-weighted PolarityAssessment that
keeps story framing honest: a positive trend can't be labelled risk unless negative
signals genuinely dominate. Consumed by archetype selection so dashboards, presentations,
and the studio frame consistently.
"""

from .engine import classify_polarity
from .models import Polarity, PolarityAssessment

__all__ = ["classify_polarity", "Polarity", "PolarityAssessment"]
