"""
Executive Metric Intelligence (Phase 67A).

Deterministic (no LLM), additive layer on top of the existing intelligence pipeline that decides
*which* metric an executive would naturally consider the headline — not merely the statistically
strongest one. Three concerns, three modules:

  * ``classifier`` (Ruleset 1/2) — ``classify_metric()`` assigns every candidate to one of five
    classes (Executive/Business/Operational/Structural/Technical), reusing EKL's authored
    ``concept.importance``/``concept_role`` and metric_intelligence's own tier as the sole inputs.
  * ``importance`` (Ruleset 3) — ``score_business_importance()`` combines seven named, weighted
    factors into one 0-100 score with itemized reasons, never ranking by statistical score alone.
  * ``headline`` (Ruleset 1/5) — ``hierarchy_preferred_headline()`` the gate: a Structural/Technical
    metric must never be the headline while a Business/Executive KPI exists anywhere in the ranking.

Wired into ``studio_session/orchestrator.py::_headline_from_ranking`` (the live headline pick) and
``intelligence_layer/figures.py::_lead_forecast_metric`` (Ruleset 6 — the no-tier-1-forecast
fallback), and reused (zero duplicated logic) by four new ``qa_engine`` checks.
"""

from .classifier import classify_metric
from .headline import classify_candidates, hierarchy_preferred_headline
from .importance import score_business_importance
from .models import (
    CLASS_ORDER,
    NON_PROMOTABLE,
    PROTECTED,
    ImportanceBreakdown,
    MetricClass,
    MetricClassification,
)

__all__ = [
    "MetricClass", "MetricClassification", "ImportanceBreakdown",
    "NON_PROMOTABLE", "PROTECTED", "CLASS_ORDER",
    "classify_metric", "classify_candidates",
    "score_business_importance",
    "hierarchy_preferred_headline",
]
