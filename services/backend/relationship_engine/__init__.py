"""
Relationship engine (Phase 20, slice 3).

Detects validated, cardinality-classified joins (declared FK > name match > value
overlap) and assembles them into a :class:`RelationshipGraph` with join-path
finding, hierarchy detection, and fan-trap flagging — the structural foundation
for multi-table analytical cognition and the safe query planner.
"""

from .detector import detect_relationships
from .graph import build_relationship_graph
from .models import (
    Cardinality,
    Hierarchy,
    JoinStep,
    Relationship,
    RelationshipBasis,
    RelationshipGraph,
)

__all__ = [
    "detect_relationships",
    "build_relationship_graph",
    "Cardinality",
    "Hierarchy",
    "JoinStep",
    "Relationship",
    "RelationshipBasis",
    "RelationshipGraph",
]
