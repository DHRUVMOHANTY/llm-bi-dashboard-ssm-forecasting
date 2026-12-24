"""
Phase 40 — Canonical Fact Store & Narrative Source Unification.

Desired architecture:  Analytics → CanonicalFactStore → Narrative Engines consume facts only.

One resolved fact per metric (value, YoY, direction, confidence), derived from the existing
Figure Registry — never recomputed by a narrative engine. Engines look up the fact; they do not
calculate YoY, growth %, sign, direction, or magnitude. A recomputation that disagrees with the
store is recorded as a violation (regression signal), and the canonical value is used regardless.
"""
from __future__ import annotations

from .models import (
    CanonicalFact, CanonicalFactStore, direction_of, normalize,
    UP, DOWN, STABLE, UNKNOWN, STABLE_BAND_PCT, INCOHERENT_PCT,
)
from .build import build_canonical_store, from_figure_registry
from .violations import (
    FactViolation, record_violation, get_violations, drain_violations, reset_violations,
)

__all__ = [
    "CanonicalFact", "CanonicalFactStore", "direction_of", "normalize",
    "UP", "DOWN", "STABLE", "UNKNOWN", "STABLE_BAND_PCT", "INCOHERENT_PCT",
    "build_canonical_store", "from_figure_registry",
    "FactViolation", "record_violation", "get_violations", "drain_violations", "reset_violations",
]
