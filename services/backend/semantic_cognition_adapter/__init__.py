"""
Semantic cognition adapter (Phase 20.5, slice 1).

``derive_findings(config)`` bridges the semantic runtime to the existing cognition
stack: it reasons cross-entity and metric-aware over a SemanticModel and emits ranked
:class:`Finding` objects (the narrative planner's own type) plus a data-driven story
archetype. This is the single findings path, now fed by the semantic runtime.
"""

from .engine import derive_findings
from .models import ExploredQuery, FindingBundle, FindingDTO
from .selectors import focus_dimensions, focus_measures, primary_time_dimension

__all__ = [
    "derive_findings",
    "FindingBundle",
    "FindingDTO",
    "ExploredQuery",
    "focus_measures",
    "focus_dimensions",
    "primary_time_dimension",
]
