"""
Data connector layer (Phase 20, slice 1).

Public surface: build a :class:`ConnectionConfig`, ask the registry for a
:class:`Connector`, call ``introspect()`` → :class:`SourceDescriptor`. Everything
downstream (schema discovery, relationship detection, semantic modeling) consumes
that descriptor and is fully decoupled from concrete drivers.
"""

from .base import Connector
from .errors import (
    ConnectionFailedError,
    ConnectorError,
    IntrospectionError,
    UnsupportedSourceError,
)
from .models import (
    ColumnDescriptor,
    ConnectionConfig,
    ForeignKeyRef,
    NormalizedType,
    RelationshipCandidate,
    SourceDescriptor,
    SourceKind,
    TableDescriptor,
)
from .registry import get_connector, register, supported_kinds

__all__ = [
    "Connector",
    "ConnectionConfig",
    "ColumnDescriptor",
    "ForeignKeyRef",
    "NormalizedType",
    "RelationshipCandidate",
    "SourceDescriptor",
    "SourceKind",
    "TableDescriptor",
    "ConnectorError",
    "ConnectionFailedError",
    "IntrospectionError",
    "UnsupportedSourceError",
    "get_connector",
    "register",
    "supported_kinds",
]
