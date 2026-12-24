"""
Semantic model layer (Phase 20, slice 4) — the business-entity source of truth.

``build_model_from_source`` is the one-call composition of the whole upstream
pipeline: a connector's :class:`SourceDescriptor` → discovery → relationships →
:class:`SemanticModel`. Everything analytical above this binds to the model's
entity/measure/dimension *names*, not raw table.column strings.
"""

from data_connectors.models import SourceDescriptor

from .builder import build_semantic_model, drop_views
from .models import (
    Dimension,
    Entity,
    EntityRelationship,
    FieldRef,
    Hierarchy,
    Measure,
    MetricType,
    SemanticModel,
    TimeDimension,
)


def build_model_from_source(source: SourceDescriptor, name: str | None = None) -> SemanticModel:
    """Full convenience pipeline: discovery + relationship graph + model assembly."""
    from relationship_engine import build_relationship_graph
    from schema_discovery import discover_source

    profiles = discover_source(source)
    source, profiles = drop_views(source, profiles)
    graph = build_relationship_graph(source, profiles)
    return build_semantic_model(source, profiles, graph, name=name)


__all__ = [
    "build_semantic_model",
    "build_model_from_source",
    "drop_views",
    "SemanticModel",
    "Entity",
    "EntityRelationship",
    "Measure",
    "MetricType",
    "Dimension",
    "TimeDimension",
    "Hierarchy",
    "FieldRef",
]
