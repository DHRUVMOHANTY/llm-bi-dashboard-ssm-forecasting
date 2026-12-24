"""
Executive Metric Intelligence contracts (Phase 67A).

Plain dataclasses only — no computation lives here (mirrors ``business_plausibility.models``).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class MetricClass(str, Enum):
    """Ruleset 1 — Executive Metric Hierarchy. Every metric belongs to exactly one class."""
    EXECUTIVE = "executive"      # Revenue, Gross Margin, Customer Lifetime Value
    BUSINESS = "business"        # Attrition Rate, Inventory Value
    OPERATIONAL = "operational"  # Payroll Cost, Employee Count
    STRUCTURAL = "structural"    # Record Count
    TECHNICAL = "technical"      # Missing Values


# Classes that must never become the executive headline while a PROTECTED candidate exists
# (Ruleset 1: "Structural metrics must never become the executive headline if a Business or
# Executive KPI exists"). Technical is included for the same reason — a data-quality metric is
# even further from a business headline than a structural row-count.
NON_PROMOTABLE: frozenset[MetricClass] = frozenset({MetricClass.STRUCTURAL, MetricClass.TECHNICAL})

# Classes a Structural/Technical winner may be replaced by.
PROTECTED: frozenset[MetricClass] = frozenset({MetricClass.EXECUTIVE, MetricClass.BUSINESS})

# Display/severity order, most executive-relevant first.
CLASS_ORDER: dict[MetricClass, int] = {
    MetricClass.EXECUTIVE: 0, MetricClass.BUSINESS: 1, MetricClass.OPERATIONAL: 2,
    MetricClass.STRUCTURAL: 3, MetricClass.TECHNICAL: 4,
}


@dataclass(frozen=True)
class MetricClassification:
    name: str
    metric_class: MetricClass
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {"name": self.name, "class": self.metric_class.value, "reasons": list(self.reasons)}


@dataclass(frozen=True)
class ImportanceBreakdown:
    """Ruleset 3 — Business Importance Score. ``components`` holds each of the seven named
    factors' point contribution (already weighted); ``score`` is their sum, 0-100."""
    name: str
    score: float
    components: dict
    reasons: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "name": self.name, "score": round(self.score, 2),
            "components": {k: round(v, 2) for k, v in self.components.items()},
            "reasons": list(self.reasons),
        }
