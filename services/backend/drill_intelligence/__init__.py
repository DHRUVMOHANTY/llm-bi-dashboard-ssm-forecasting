"""
Drill intelligence (Phase 22, slice 8).

``detect_drill_paths(model, graph)`` derives entity / geographic / time drill hierarchies
(Category ▸ Product, Country ▸ City, Year ▸ Month per date role). ``apply_drill_order``
makes breakdown selection drill-coherent. The single source of truth for how users move
from summary to detail, consistent across dashboards, presentations, findings, and studio.
"""

from .engine import apply_drill_order, detect_drill_paths, drill_paths_for
from .models import DrillKind, DrillPath

__all__ = ["detect_drill_paths", "drill_paths_for", "apply_drill_order", "DrillPath", "DrillKind"]
