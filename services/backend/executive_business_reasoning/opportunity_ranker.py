"""
Phase 69, Module 7 — Opportunity Ranking.

Ranks the SAME evidence-backed ``Risk``/``Recommendation`` objects the platform already computes
(Phase 29B.2/29B.3) — never invents a new "opportunity" concept. Score blends Business Impact
(authored concept importance — falls back to the risk/recommendation's own severity/impact when
the metric is unauthored), an ROI proxy (the risk/recommendation's own magnitude signal), Strategic
Importance (Module 2's priority tier, numeric) and Confidence — a named, deterministic weighted sum,
not a black box.
"""
from __future__ import annotations

from ._common import resolve_concept
from .models import TIER_DIAGNOSTIC, TIER_PRIMARY, TIER_SECONDARY, TIER_SUPPORTING, Opportunity
from .priority_graph import tier_for_metric

_TIER_WEIGHT = {TIER_PRIMARY: 1.0, TIER_SECONDARY: 0.7, TIER_SUPPORTING: 0.4, TIER_DIAGNOSTIC: 0.2}
_UNAUTHORED_TIER_WEIGHT = 0.3

_W_IMPACT, _W_ROI, _W_STRATEGIC, _W_CONFIDENCE = 0.35, 0.25, 0.25, 0.15


def _business_impact(metric: str | None, adapter, fallback: float) -> float:
    concept = resolve_concept(metric, adapter) if metric else None
    return concept.importance if concept is not None else fallback


def _strategic_importance(metric: str | None, adapter) -> float:
    tier = tier_for_metric(metric, adapter) if metric else None
    return _TIER_WEIGHT.get(tier, _UNAUTHORED_TIER_WEIGHT)


def _score(business_impact: float, roi_proxy: float, strategic_importance: float,
           confidence: float) -> float:
    return (_W_IMPACT * business_impact + _W_ROI * roi_proxy
            + _W_STRATEGIC * strategic_importance + _W_CONFIDENCE * confidence)


def rank_opportunities(bundle, adapter, *, top_n: int = 5) -> list[Opportunity]:
    """The top ``top_n`` opportunities across every current risk and forecast-aware
    recommendation, ranked by the named weighted score. Empty when neither list is populated."""
    opportunities: list[Opportunity] = []

    for r in getattr(bundle, "risks", None) or []:
        impact = _business_impact(r.metric, adapter, fallback=r.severity)
        strategic = _strategic_importance(r.metric, adapter)
        score = _score(impact, r.severity, strategic, r.confidence)
        opportunities.append(Opportunity(
            title=r.title, source_type="risk", metric=r.metric, business_impact=impact,
            roi_proxy=r.severity, strategic_importance=strategic, confidence=r.confidence,
            score=score, rationale=r.impact or r.mitigation or ""))

    for rec in getattr(bundle, "recommendations_v2", None) or []:
        impact = _business_impact(rec.metric, adapter, fallback=rec.impact)
        strategic = _strategic_importance(rec.metric, adapter)
        score = _score(impact, rec.impact, strategic, rec.confidence)
        opportunities.append(Opportunity(
            title=rec.title, source_type="recommendation", metric=rec.metric,
            business_impact=impact, roi_proxy=rec.impact, strategic_importance=strategic,
            confidence=rec.confidence, score=score, rationale=rec.rationale))

    opportunities.sort(key=lambda o: (-o.score, o.title))
    return opportunities[:top_n]
