"""
Phase 37.2 — Decision scoring.

Turns an already-chosen action (the canonical decision + its supporting recommendation,
forecast and cost-of-inaction) into a six-dimension DecisionScore so decisions can be ranked.

This module COMPUTES NO NEW ANALYTICS. Impact/confidence/urgency are read off the evidence
the package already produced; reversibility and execution-difficulty are transparent, documented
heuristics keyed to the *shape* of the action verb (an honest proxy — there is no field in the
data that measures "how reversible is building a growth engine", and we say so rather than
inventing precision).
"""
from __future__ import annotations

from .models import DecisionScore

_URGENCY_10 = {"critical": 9.5, "high": 7.5, "moderate": 5.0, "low": 3.0}
_SEVERITY_10 = {"critical": 9.5, "high": 7.5, "moderate": 6.0, "low": 4.0}

# Action-verb → (reversibility, executability). Documented heuristic, applied to the
# recommended action text. "Easy + reversible" (monitor) scores high on both; a heavy capital
# commitment (build / restructure) is harder and less reversible — but never irreversible.
_ACTION_SHAPE = {
    "monitor": (8.5, 8.5), "hold": (8.5, 8.0), "investigate": (8.0, 7.5),
    "optimis": (7.0, 6.5), "optimize": (7.0, 6.5), "stabil": (6.5, 6.0),
    "diversif": (5.5, 4.5), "broaden": (5.5, 5.0), "rebalance": (6.0, 5.5),
    "double": (4.5, 6.0), "double-fund": (4.5, 6.0), "accelerate": (5.0, 5.5),
    "invest": (4.5, 5.0), "build": (4.0, 4.0), "restructure": (3.5, 3.5),
}
_DEFAULT_SHAPE = (5.5, 5.5)


def _action_shape(action: str) -> tuple[float, float]:
    low = (action or "").lower()
    for key, shape in _ACTION_SHAPE.items():
        if key in low:
            return shape
    return _DEFAULT_SHAPE


def score_decision(*, action: str, recommendation=None, inaction=None,
                   decision_confidence=None, forecast=None, figure=None,
                   ranking=None, metric: str | None = None,
                   authority=None) -> DecisionScore:
    """Score the recommended action on six 0–10 dimensions (37.2)."""
    # impact — the larger of the recommendation's modelled impact and the materiality implied
    # by the cost of inaction (a moderate forecast erosion still makes acting moderately impactful).
    rec_impact = _g(recommendation, "impact")
    impact = (float(rec_impact) * 10.0) if rec_impact is not None else 0.0
    impact = max(impact, _SEVERITY_10.get(_g(inaction, "severity", "low"), 0.0) - 1.0)
    fg = _g(figure, "forecast_growth")
    if fg is not None:
        impact = max(impact, min(10.0, abs(float(fg)) / 4.0 + 3.0))
    if impact == 0.0:
        impact = 5.0

    # confidence — the blended decision confidence (0–100) → 0–10, else recommendation conf.
    if decision_confidence is not None:
        confidence = float(getattr(decision_confidence, "score", 0.0)) / 10.0
    else:
        rc_conf = _g(recommendation, "confidence")
        a_conf = getattr(authority, "confidence", None)
        confidence = float(rc_conf if rc_conf is not None else (a_conf if a_conf is not None else 0.6)) * 10.0

    # urgency — recommendation urgency label, else cost-of-inaction severity.
    urg_label = _g(recommendation, "urgency") or _g(inaction, "severity") or "moderate"
    urgency = _URGENCY_10.get(str(urg_label).lower(), 5.0)

    reversibility, executability = _action_shape(action)

    # strategic alignment — the action is, by construction, about the lead strategic metric;
    # use that metric's importance from the metric-intelligence ranking when available.
    alignment = 7.0
    if ranking is not None and metric:
        imp = _ranking_importance(ranking, metric)
        if imp is not None:
            alignment = min(10.0, max(3.0, imp * 10.0))

    return DecisionScore.compute(
        impact=impact, confidence=confidence, urgency=urgency,
        reversibility=reversibility, execution_difficulty=executability,
        strategic_alignment=alignment)


def _ranking_importance(ranking, metric: str) -> float | None:
    profiles = getattr(ranking, "profiles", None) or []
    low = metric.lower()
    for p in profiles:
        if str(getattr(p, "name", "")).lower() == low:
            score = getattr(p, "importance_score", None)
            if score is not None:
                return float(score) / (100.0 if score > 1.0 else 1.0)
    return None


def _g(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)
