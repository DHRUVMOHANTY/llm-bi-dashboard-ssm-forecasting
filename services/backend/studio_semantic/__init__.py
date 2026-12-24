"""
Semantic Communication Studio (Phase 20.5, slice 5).

Lets the studio prompt against a connected source's *business vocabulary* — entities,
measures (incl ratios), dimensions — and generate semantic dashboards/presentations/
memos through the unified runtime. Reuses the Phase-19 intent engine for surface/
audience/archetype/density; adds semantic focus resolution against the model.
"""

from .models import SemanticEntities, SemanticFocus
from .prompt_alignment import validate_prompt_alignment
from .resolver import resolve_semantic_focus

__all__ = ["resolve_semantic_focus", "SemanticFocus", "SemanticEntities", "validate_prompt_alignment"]
