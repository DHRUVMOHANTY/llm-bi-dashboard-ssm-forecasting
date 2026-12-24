"""
Effective-schema persistence (Phase 21, slice 3).

Resolves a session artifact's base + override stack and writes the result into the same
registries the viewers read — so an edited artifact updates in place at its existing
route. Session is duck-typed (``.schemas`` / ``.overrides``) to avoid an import cycle.
"""

from __future__ import annotations

from typing import Any

from .resolve import resolve_effective


def effective_schema(session, artifact) -> dict[str, Any] | None:
    base = session.schemas.get(artifact.id)
    if base is None:
        return None
    return resolve_effective(base, artifact.kind, session.overrides.get(artifact.id, []))


def persist_effective(session, artifact) -> dict[str, Any] | None:
    """Resolve + write the effective schema; sync the artifact title. Returns it."""
    eff = effective_schema(session, artifact)
    if eff is None:
        return None
    repersist(artifact.kind, eff)
    if isinstance(eff.get("title"), str):
        artifact.title = eff["title"]
    return eff


def repersist(kind: str, schema: dict[str, Any]) -> None:
    """Write a schema to its registry (lazy api import keeps the module cycle-free)."""
    if kind == "dashboard":
        from api.generate import _persist_and_register
        _persist_and_register(schema)
    elif kind == "presentation":
        from api.generate import _persist_and_register_presentation
        _persist_and_register_presentation(schema)
    elif kind == "memo":
        from api.studio import _persist_and_register_memo
        _persist_and_register_memo(schema)
