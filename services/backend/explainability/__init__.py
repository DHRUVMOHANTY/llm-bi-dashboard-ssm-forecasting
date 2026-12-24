"""
Unified Explainability (Phase 54I).

ONE read-only provenance layer over a request's Business Context — the single source of provenance.
Every consumer references the same :class:`Explainability` object rather than re-deriving its own;
inert (byte-identical) when the Narrative Adapter is unavailable.
"""

from .models import Explainability
from .service import build_explainability

__all__ = ["Explainability", "build_explainability"]
