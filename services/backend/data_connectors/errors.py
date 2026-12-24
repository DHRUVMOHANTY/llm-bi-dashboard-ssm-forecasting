"""Connector-layer error taxonomy — surfaced as clean API errors, never raw driver tracebacks."""

from __future__ import annotations


class ConnectorError(Exception):
    """Base class for every recoverable connector failure."""


class UnsupportedSourceError(ConnectorError):
    """No connector is registered for the requested SourceKind."""


class ConnectionFailedError(ConnectorError):
    """The source rejected the connection (bad creds, host unreachable, missing file)."""


class IntrospectionError(ConnectorError):
    """The source connected but structure could not be read."""
