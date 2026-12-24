"""
Schema discovery engine (Phase 20, slice 2).

Turns the connector's structural :class:`~data_connectors.models.TableDescriptor`
into a semantic :class:`SemanticTableProfile` — the analytical reading (measures,
dimensions, time spine, identifiers, table role) that the relationship engine and
semantic model build on.
"""

from data_connectors.models import SourceDescriptor

from .classifier import discover_table, is_identifier_like_name
from .models import (
    NumericSemantic,
    SemanticField,
    SemanticRole,
    SemanticTableProfile,
)


def discover_source(source: SourceDescriptor) -> list[SemanticTableProfile]:
    """Discover every table in an introspected source."""
    return [discover_table(t) for t in source.tables]


__all__ = [
    "discover_table",
    "discover_source",
    "is_identifier_like_name",
    "SemanticField",
    "SemanticRole",
    "SemanticTableProfile",
    "NumericSemantic",
]
