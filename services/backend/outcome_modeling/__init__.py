"""
Phase 38 — Impact Simulation & Outcome Modeling.

Answers "what happens if we actually do it?" with QUALITATIVE outcome scenarios (best / base /
worst), a decision-impact translation, a tangible cost-of-inaction expansion, and the five
executive questions. It is a reasoning layer over the DecisionPackage + EvidenceGraph — no new
forecasting, no new causal analysis, and no fabricated precision (38.4 / 38.11).

  models           — OutcomeScenario, ScenarioCase, DecisionImpact, OutcomeModel
  simulator        — archetype-keyed qualitative best/base/worst cases
  scenario_builder — build_scenarios() + cost-of-inaction expansion + executive Q&A
  confidence       — reuse DecisionConfidence to gate uncertainty + time horizon
  surface_adapter  — dashboard outcome card / memo outcomes section / outcome scenarios slide
"""
from __future__ import annotations

from .models import OutcomeScenario, ScenarioCase, DecisionImpact, OutcomeModel
from .simulator import simulate_cases
from .confidence import outcome_confidence, time_horizon
from .scenario_builder import build_scenarios, answer_executive_question, expand_inaction
from .surface_adapter import (
    outcome_block, inject_dashboard, inject_memo, inject_presentation,
)

__all__ = [
    "OutcomeScenario", "ScenarioCase", "DecisionImpact", "OutcomeModel",
    "simulate_cases", "outcome_confidence", "time_horizon",
    "build_scenarios", "answer_executive_question", "expand_inaction",
    "outcome_block", "inject_dashboard", "inject_memo", "inject_presentation",
]
