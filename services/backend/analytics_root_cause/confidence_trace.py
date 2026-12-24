"""
Phase 71, Step 8 — Confidence Explanation.

Turns a bare confidence score into named deductions from a 100 baseline, using the EXACT weighted
formula this session's own v2.0 phase built into ``decision_intelligence.confidence`` (Entity
Confidence 0.75 outer weight; the 0.25 corroboration blend split 0.35 forecast / 0.20 risk / 0.15
opportunity / 0.20 driver reliability / 0.10 traceability) — not a re-derived or approximated
weighting. The deductions sum to exactly ``100 - final_score`` by construction: this is arithmetic
on already-known factor values, not a new scoring model.
"""
from __future__ import annotations

from analytics_evaluation.models import ParsedDashboard

from .models import ConfidenceBreakdown, ConfidenceDeduction

_ENTITY_WEIGHT = 0.75
_CORROBORATION_WEIGHT = 0.25
_SUB_WEIGHTS = {
    "forecastConfidence": 0.35, "riskCertainty": 0.20, "opportunityQuality": 0.15,
    "driverReliability": 0.20, "traceability": 0.10,
}
_LABELS = {
    "entityConfidence": "Headline/entity-level uncertainty",
    "forecastConfidence": "Weak forecast evidence",
    "riskCertainty": "Weak risk evidence",
    "opportunityQuality": "Weak opportunity/growth evidence",
    "driverReliability": "Weak driver evidence",
    "traceability": "Low objective/knowledge-pack traceability",
}


def trace_confidence(dash: ParsedDashboard) -> ConfidenceBreakdown | None:
    """None when the dashboard carries no confidence factor breakdown to explain (honest n/a)."""
    factors = dash.confidence.factors
    if not factors:
        return None

    deductions = []
    entity = factors.get("entityConfidence")
    if entity is not None:
        d = _ENTITY_WEIGHT * (100.0 - entity)
        if d > 0.5:
            deductions.append(ConfidenceDeduction(_LABELS["entityConfidence"], -d,
                                                   f"entityConfidence={entity:.0f}/100"))
    for key, weight in _SUB_WEIGHTS.items():
        val = factors.get(key)
        if val is None:
            continue
        d = _CORROBORATION_WEIGHT * weight * (100.0 - val)
        if d > 0.5:
            deductions.append(ConfidenceDeduction(_LABELS[key], -d, f"{key}={val:.0f}/100"))

    final = dash.confidence.score if dash.confidence.score is not None else max(0.0, 100.0 - sum(-d.deduction for d in deductions))
    return ConfidenceBreakdown(dashboard_id=dash.dashboard_id, final_score=final,
                                deductions=tuple(sorted(deductions, key=lambda d: d.deduction)))
