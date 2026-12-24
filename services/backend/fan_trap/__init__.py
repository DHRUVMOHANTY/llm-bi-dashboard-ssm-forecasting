"""
Fan-trap enforcement (Phase 22, slice 5).

``enforce_fan_safety(plan, model, graph)`` detects fan-out joins that would double-count an
additive/RowExpr/count measure and either repairs the plan (distinct-safe count,
sub-aggregation to the fact grain) or marks it unsafe so the runtime refuses to execute it.
Guarantees no inflated number ever reaches rendering. Connector-agnostic.
"""

from .enforcer import enforce_fan_safety
from .models import FanAssessment, FanRepair

__all__ = ["enforce_fan_safety", "FanAssessment", "FanRepair"]
