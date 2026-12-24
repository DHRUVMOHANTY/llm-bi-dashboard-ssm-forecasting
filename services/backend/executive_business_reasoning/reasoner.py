"""
Phase 69 — Executive Business Reasoning Engine: orchestration.

``reason()`` runs every module (Modules 1-8, 10-12) over an already-built bundle and returns ONE
:class:`~executive_business_reasoning.models.ReasoningBundle` — mirrors
``business_plausibility.validator.validate()``'s shape exactly: non-fatal by construction (a
failure in any single module degrades to an empty list/default, never raises), additive (attached
to ``CanonicalExecutiveAnalysis.reasoning``, never mutates the bundle/drivers/risks/recommendations
it reasons over).

Module 9 (contradictions) is checked TWICE by design: once here (before Decision Intelligence
runs, catching KPI-vs-KPI and narrative-vs-KPI contradictions) and again via
:func:`refresh_contradictions` once a ``DecisionPackage`` exists (catching a contradiction between
the FINAL recommended action and the observed KPI trend) — the same "two-pass enrichment" pattern
already used for ``narrative_enrichment``'s concept resolution (Phase 55B).
"""
from __future__ import annotations

import logging

from ._common import resolve_concept
from .causal_graph import build_causal_graph
from .contradiction_engine import detect_contradictions
from .cross_kpi_reasoner import reason_cross_kpi
from .driver_engine import explain_drivers
from .insight_quality import score_insights
from .models import CausalGraph, ExecutiveStory, ReasoningBundle
from .objective_engine import executive_objectives, match_objective
from .opportunity_ranker import rank_opportunities
from .pattern_detector import detect_patterns
from .priority_graph import build_priority_hierarchy, tier_for_metric
from .recommendation_engine import generate_recommendations
from .story_builder import build_story

log = logging.getLogger(__name__)
_NO_DEFAULT = object()


def _safe(fn, *args, default=_NO_DEFAULT, **kwargs):
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        log.warning("executive_business_reasoning: %s skipped: %s", getattr(fn, "__name__", fn), e)
        return None if default is _NO_DEFAULT else default


def reason(bundle, *, adapter=None, briefing=None, decision_pkg=None,
           metric: str = "", domain: str = "") -> ReasoningBundle:
    """Build the full EBRE reasoning bundle for ``metric``. Never raises."""
    notes: list[str] = []
    if adapter is None or not getattr(adapter, "is_available", False):
        notes.append("Narrative Adapter unavailable this request — objectives/priorities/causal "
                      "graph/opportunities/recommendations are empty or generically derived; "
                      "nothing here is fabricated to fill the gap.")

    objectives = _safe(executive_objectives, adapter, default=[])
    priorities = _safe(build_priority_hierarchy, adapter, default=[])
    graph = _safe(build_causal_graph, adapter, default=CausalGraph())

    concept = resolve_concept(metric, adapter) if metric else None
    primary_objective = match_objective(concept.id, objectives) if concept is not None else None
    headline_tier = _safe(tier_for_metric, metric, adapter, default=None) if metric else None

    cross_kpi_patterns = (_safe(reason_cross_kpi, metric, bundle, adapter, graph, default=[])
                           if metric else [])
    strategic_patterns = _safe(detect_patterns, metric, bundle, default=[]) if metric else []
    driver_explanations = (_safe(explain_drivers, metric, bundle, adapter, graph, default=[])
                            if metric else [])
    opportunities = _safe(rank_opportunities, bundle, adapter, default=[])
    recommendations = _safe(generate_recommendations, bundle, adapter, graph, default=[])
    contradictions = _safe(detect_contradictions, bundle, adapter, briefing=briefing,
                            decision_pkg=decision_pkg, default=[])
    story = _safe(build_story, metric, bundle, adapter, primary_objective=primary_objective,
                  cross_kpi_patterns=cross_kpi_patterns, driver_explanations=driver_explanations,
                  opportunities=opportunities, recommendations=recommendations,
                  default=ExecutiveStory())
    insight_scores = _safe(score_insights, recommendations, driver_explanations,
                            cross_kpi_patterns, default=[])

    return ReasoningBundle(
        metric=metric, domain=domain, objectives=objectives, primary_objective=primary_objective,
        priorities=priorities, headline_tier=headline_tier, causal_graph=graph,
        cross_kpi_patterns=cross_kpi_patterns, strategic_patterns=strategic_patterns,
        driver_explanations=driver_explanations, opportunities=opportunities,
        recommendations=recommendations, contradictions=contradictions, story=story,
        insight_scores=insight_scores, notes=notes)


def refresh_contradictions(reasoning: ReasoningBundle, bundle, adapter, *,
                            briefing=None, decision_pkg=None) -> None:
    """Re-run Module 9 once a ``DecisionPackage`` exists, so a contradiction between the FINAL
    recommended action and the observed KPI trend is caught too. Mutates ``reasoning.contradictions``
    in place; never raises."""
    if reasoning is None:
        return
    reasoning.contradictions = _safe(detect_contradictions, bundle, adapter, briefing=briefing,
                                      decision_pkg=decision_pkg, default=reasoning.contradictions)
