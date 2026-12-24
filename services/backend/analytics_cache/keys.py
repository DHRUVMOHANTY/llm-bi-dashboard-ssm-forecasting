"""
Deterministic cache keys (Phase 20, slice 8).

A key is a content hash, so identical inputs collapse to the same entry regardless of
object identity. The *model* key folds in a file's mtime so editing a CSV busts the
cached semantic model automatically; the *query* key folds in the model key so a query
result can never outlive the model it was computed against.
"""

from __future__ import annotations

import hashlib
import json
import os

from data_connectors.models import ConnectionConfig


def _hash(obj) -> str:
    blob = json.dumps(obj, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:20]


def model_signature(config: ConnectionConfig) -> str:
    """Identity of the *source structure* — what the semantic model is built from."""
    base = {
        "kind": config.kind.value,
        "dsn": config.dsn,
        "host": config.host,
        "port": config.port,
        "database": config.database,
        "schemas": config.include_schemas,
        "file": config.file_path,
    }
    if config.file_path:
        try:
            base["mtime"] = os.path.getmtime(config.file_path)
        except OSError:
            base["mtime"] = None
    return _hash(base)


def query_signature(model_sig: str, spec) -> str:
    """Identity of a query *against a specific model state*."""
    spec_obj = spec.model_dump(mode="json") if hasattr(spec, "model_dump") else spec
    return _hash({"model": model_sig, "spec": spec_obj})
