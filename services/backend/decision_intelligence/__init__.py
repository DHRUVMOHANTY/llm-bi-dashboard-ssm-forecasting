"""
Phase 37 — Decision Intelligence.

Upgrades the platform from an analytical system ("what happened / why / what next") into a
decision-support system ("what should leadership do, why, and what happens if they do nothing").

It is a REASONING layer over existing intelligence — the canonical decision (Phase 36 Narrative
Authority), the evidence-backed recommendations (Phase 29B.3), the entity opportunities
(Phase 35), the forecasts and risks. It scores, ranks, costs and elaborates; it computes no new
analytics and it never re-decides the canonical recommendation.

  models             — DecisionScore, DecisionOption, OpportunityRank, InactionRisk,
                       DecisionConfidence, DecisionPackage
  scoring            — six-dimension DecisionScore
  opportunity_ranker — rank Phase 35 entity opportunities
  inaction           — cost of doing nothing (the genuinely new lens)
  confidence         — 0–100 decision confidence (honest, capped when evidence is thin)
  decision_engine    — build_decision_package() from the canonical decision
  surface_adapter    — inject the leadership decision into dashboard / memo / presentation
"""
from __future__ import annotations

from .models import (
    DecisionScore, DecisionOption, OpportunityRank, InactionRisk,
    DecisionConfidence, DecisionPackage,
)
from .scoring import score_decision
from .opportunity_ranker import rank_opportunities
from .inaction import cost_of_inaction
from .confidence import decision_confidence
from .decision_engine import build_decision_package
from .surface_adapter import (
    decision_intelligence_block, leadership_decision_card,
    inject_dashboard, inject_memo, inject_presentation,
)

__all__ = [
    "DecisionScore", "DecisionOption", "OpportunityRank", "InactionRisk",
    "DecisionConfidence", "DecisionPackage",
    "score_decision", "rank_opportunities", "cost_of_inaction", "decision_confidence",
    "build_decision_package",
    "decision_intelligence_block", "leadership_decision_card",
    "inject_dashboard", "inject_memo", "inject_presentation",
]
