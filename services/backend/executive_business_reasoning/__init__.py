"""
Phase 69 — Executive Business Reasoning Engine (EBRE).

Inserted between Business Plausibility and Decision Intelligence:

    Canonical Analysis -> Business Plausibility -> Executive Business Reasoning Engine (this
    package) -> Decision Intelligence -> Executive QA -> Dashboard

Reasons about BUSINESS OBJECTIVES and KPI RELATIONSHIPS instead of individual metrics — no LLM, no
AI-generated business decisions, no heuristic prompt engineering. Every module either reads an
authored Knowledge Pack fact (``concept_role``/``polarity``/``importance``/``related``/
``kpi_dependency_graph``) or an already-computed platform artifact (findings, drivers, risks,
forecast-aware recommendations) and derives its output through a named, deterministic rule — fully
traceable, reproducible, additive.

Public surface: :func:`reason` (build a :class:`~.models.ReasoningBundle` for one canonical
analysis) and :func:`refresh_contradictions` (Module 9's second pass, once a Decision Package
exists).
"""
from __future__ import annotations

from .models import (
    CausalGraph,
    Contradiction,
    CrossKPIPattern,
    DriverExplanation,
    EBRERecommendation,
    ExecutiveObjective,
    ExecutiveStory,
    InsightScore,
    KPIPriority,
    Opportunity,
    ReasoningBundle,
    StrategicPattern,
)
from .reasoner import reason, refresh_contradictions

__all__ = [
    "reason", "refresh_contradictions", "ReasoningBundle", "ExecutiveObjective", "KPIPriority",
    "CausalGraph", "CrossKPIPattern", "StrategicPattern", "DriverExplanation", "Opportunity",
    "EBRERecommendation", "Contradiction", "ExecutiveStory", "InsightScore",
]
