"""
Connector registry — the single extensible seam for adding data sources.

A new backend is added by registering a factory against its :class:`SourceKind`;
no caller changes. This is the "connector-based and extensible" requirement of
Phase 20: the rest of the platform asks the registry for a connector by kind and
never imports a concrete connector class.
"""

from __future__ import annotations

from collections.abc import Callable

from .base import Connector
from .errors import UnsupportedSourceError
from .file_connector import FileConnector
from .models import (
    FILE_SOURCE_KINDS,
    SQL_SOURCE_KINDS,
    ConnectionConfig,
    SourceKind,
)
from .sqlalchemy_connector import SQLAlchemyConnector

ConnectorFactory = Callable[[ConnectionConfig], Connector]

_REGISTRY: dict[SourceKind, ConnectorFactory] = {}


def register(kind: SourceKind, factory: ConnectorFactory) -> None:
    """Register (or override) the factory for a source kind."""
    _REGISTRY[kind] = factory


def get_connector(config: ConnectionConfig) -> Connector:
    """Instantiate the connector for ``config.kind``. Raises if unsupported."""
    factory = _REGISTRY.get(config.kind)
    if factory is None:
        raise UnsupportedSourceError(
            f"No connector registered for source kind {config.kind!r}"
        )
    return factory(config)


def supported_kinds() -> list[SourceKind]:
    return sorted(_REGISTRY.keys(), key=lambda k: k.value)


# ── default registrations ──────────────────────────────────────────────────────
for _kind in SQL_SOURCE_KINDS:
    register(_kind, SQLAlchemyConnector)
for _kind in FILE_SOURCE_KINDS:
    register(_kind, FileConnector)
