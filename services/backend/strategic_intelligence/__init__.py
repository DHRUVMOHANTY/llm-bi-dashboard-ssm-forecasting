"""
Phase 32 — Strategic Intelligence Layer.

Upgrades the insight graph from KPI/observation reasoning to strategic reasoning:
  Evidence → Driver → Dependency → Risk → Forecast → Decision

Board members do not care about large numbers. They care about:
  - Dependencies (what does the business rely on?)
  - Fragilities (what could break it?)
  - Durability (is this driver repeatable?)
  - Forward risks (what could happen next?)
  - Decisions (what should leadership do?)

All reasoning is deterministic and traceable. If evidence does not exist:
  return "insufficient evidence". Never fabricate.
"""
from .strategic_scoring import StrategicScore, score_risk, score_driver
from .dependency_detector import Dependency, extract_dependencies
from .durability_classifier import Durability, DriverDurability, classify_driver, classify_all_drivers
from .risk_escalation import CompoundRisk, escalate_risks
from .decision_engine import DecisionRequired, build_decision

__all__ = [
    "StrategicScore", "score_risk", "score_driver",
    "Dependency", "extract_dependencies",
    "Durability", "DriverDurability", "classify_driver", "classify_all_drivers",
    "CompoundRisk", "escalate_risks",
    "DecisionRequired", "build_decision",
]
