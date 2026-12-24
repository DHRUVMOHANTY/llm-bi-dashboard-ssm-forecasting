"""
Governance Gate — one dataset-agnostic, archetype-agnostic enforcement layer.

A Fortune 500 customer can upload a CSV or database we have never seen. The package that comes
out must still: never show one metric with two values or two directions; never render below a
consistency threshold; never assert narrative unsupported by canonical facts; apply the SAME
reconciliation to growth, decline, mixed, stasis, risk and insufficient-evidence packages; and
require every recommendation/outcome/execution step to trace to a canonical fact — with zero
dataset-specific logic.

  direction     — the one archetype→direction lookup (the only "interpretation" in the layer)
  traceability  — suppress legacy recommendations that name unmeasured metrics
  quarantine    — fail-closed degraded-but-honest surface when consistency can't be reached
  gate          — enforce_governance(): direction → conformance → traceability → fact gate → gate
"""
from __future__ import annotations

from .direction import FLAT, UP, DOWN, NONE, direction_for
from .traceability import check_traceability
from .quarantine import quarantine_surface
from .gate import GovernanceVerdict, enforce_governance

__all__ = [
    "FLAT", "UP", "DOWN", "NONE", "direction_for",
    "check_traceability", "quarantine_surface",
    "GovernanceVerdict", "enforce_governance",
]
