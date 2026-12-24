"""
Fan-trap enforcement contracts (Phase 22, slice 5).

A *fan-trap* is a join that makes an additive measure double-count: aggregating a measure
across a join to a finer or sibling grain multiplies its rows. The :class:`FanAssessment`
records whether a trap was detected, whether (and how) it was repaired, and the confidence
— the explainability the spec asks for. Pure data over QueryPlan / AggregationPlan /
RelationshipGraph signals; no connector specifics.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class FanRepair(str, Enum):
    NONE = "none"                        # no trap, nothing to do
    DISTINCT_SAFE = "distinct_safe"      # a count → COUNT(DISTINCT fact_pk)
    SUB_AGGREGATION = "sub_aggregation"  # additive/RowExpr → dedupe to fact grain, then SUM
    FACT_LEVEL = "fact_level"            # measure kept at its own grain (drop the fan dim)
    REJECT = "reject"                    # cannot repair safely → widget must not render


class FanAssessment(BaseModel):
    fan_trap_detected: bool = False
    fan_safe: bool = True
    unsafe_tables: list[str] = Field(default_factory=list)     # finer/sibling grains joined in
    grouped_unsafe: list[str] = Field(default_factory=list)    # unsafe tables used as group-bys
    repair_applied: bool = False
    repair_strategy: FanRepair = FanRepair.NONE
    confidence: float = 1.0
    detail: str = ""

    def as_dict(self) -> dict:
        return {
            "fan_trap_detected": self.fan_trap_detected,
            "fan_safe": self.fan_safe,
            "unsafe_tables": self.unsafe_tables,
            "repair_applied": self.repair_applied,
            "repair_strategy": self.repair_strategy.value,
            "confidence": self.confidence,
            "detail": self.detail,
        }
