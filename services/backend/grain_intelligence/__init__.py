"""
Grain intelligence (Phase 22, slice 4).

``analyze_grain(model)`` identifies the model's primary fact and business grain from
relationship centrality + measure importance/density + time reachability (row count is a
negligible tiebreak), with full explainability. ``grain_label`` infers the business grain
name. ``reachable_via_n1`` exposes the fan-safe reachable-table set for dimension polish.
"""

from .centrality import relationship_centrality
from .engine import analyze_grain, grain_label
from .engine import _reachable_via_n1 as reachable_via_n1
from .models import FactScore, GrainProfile

__all__ = [
    "analyze_grain",
    "grain_label",
    "relationship_centrality",
    "reachable_via_n1",
    "GrainProfile",
    "FactScore",
]
