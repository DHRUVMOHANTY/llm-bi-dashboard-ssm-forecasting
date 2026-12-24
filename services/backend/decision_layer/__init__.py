"""
Phase 29B.4 — Decision-First Consumption.

Renders the finished intelligence (figures, drivers, risks, recommendations_v2, forecasts) into
one ordered decision-first block — Briefing → Drivers → Risks → Recommendations → Forecast —
attached by every surface. Creates no new intelligence; honest empty states, never fabricated.
"""
from .engine import build_decision_layer, decision_layer_block
from .models import DecisionLayer, ExecutiveBriefing

__all__ = ["DecisionLayer", "ExecutiveBriefing", "build_decision_layer", "decision_layer_block"]
