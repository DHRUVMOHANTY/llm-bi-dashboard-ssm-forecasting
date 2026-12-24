"""
Phase 27 S4 — Insight Prioritization.

Ranks the ExecutiveInsights (Phase 26 S2) the bundle already produced so the most
decision-relevant insight appears first — the way a partner orders a findings page. The
ranking is a deterministic blend of four factors, NEVER metric availability:

  business_impact       — how big the move is (magnitude × business severity)
  strategic_importance  — how decision-relevant the metric is (MetricRanking role/score)
  confidence            — how much we trust the signal (Finding/forecast confidence)
  forecast_effect       — whether the forward view amplifies the insight (a forecast on
                          this metric, weighted by its quality and projected magnitude)

"Do not rank by metric availability" is enforced structurally: the score reads the metric's
*strategic role* (importance_score), not whether a column happens to exist. A high-volume but
low-importance operational metric never outranks a strategic one at equal magnitude.

The LLM is not involved — this is pure scoring over existing intelligence.
"""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field

# Component weights — deterministic, sum to 1.0. Strategic importance is weighted heavily so
# that *what matters to the business* leads, not merely *what moved most*.
_W_IMPACT = 0.40
_W_STRATEGIC = 0.30
_W_CONFIDENCE = 0.15
_W_FORECAST = 0.15

_SEVERITY_WEIGHT = {"critical": 100.0, "high": 75.0, "medium": 45.0, "low": 20.0}

# Fallback strategic weight by insight category when no MetricRanking is supplied.
_CATEGORY_STRATEGIC = {
    "growth": 85.0, "risk": 78.0, "forecast": 70.0, "customer": 66.0,
    "product": 62.0, "opportunity": 60.0, "stable": 45.0, "general": 45.0,
}

_FORECAST_QUALITY = {"high": 100.0, "moderate": 60.0, "low": 30.0}


class InsightPriority(BaseModel):
    """The decomposed priority of one insight — kept for explainability (why it ranks here)."""
    business_impact: float
    strategic_importance: float
    confidence: float
    forecast_effect: float
    score: float                              # 0–100 weighted blend
    rank: int = 0                             # 1 = most important


class PrioritizedInsight(BaseModel):
    """An ExecutiveInsight with its computed priority — the unit the surfaces render in order."""
    metric: str
    observation: str = ""
    recommendation: str = ""
    severity: str = "medium"
    category: str = "general"
    polarity: str = "neutral"
    magnitude_pct: float | None = None
    priority: InsightPriority
    insight: Any = None                       # the source ExecutiveInsight (duck-typed)


# ── Public API ─────────────────────────────────────────────────────────────────

def prioritize_insights(
    insights: list,
    *,
    ranking=None,
    forecasts: dict | None = None,
) -> list[PrioritizedInsight]:
    """Rank ExecutiveInsights by the four-factor blend, most important first.

    Args:
        insights:  list[ExecutiveInsight] (duck-typed) — typically bundle.insights.
        ranking:   optional MetricRanking — supplies strategic_importance per metric.
        forecasts: optional dict[metric, ForecastResult] — supplies forecast_effect.

    Returns:
        list[PrioritizedInsight] sorted by score desc, each with rank assigned (1..N).
    """
    forecasts = forecasts or {}
    scored: list[PrioritizedInsight] = []
    for ins in insights:
        metric = getattr(ins, "metric", "") or ""
        impact = _business_impact(ins)
        strategic = _strategic_importance(metric, getattr(ins, "category", "general"), ranking)
        confidence = round(float(getattr(ins, "confidence", 0.5)) * 100.0, 1)
        forecast_eff = _forecast_effect(metric, getattr(ins, "category", ""), forecasts)
        score = round(
            _W_IMPACT * impact
            + _W_STRATEGIC * strategic
            + _W_CONFIDENCE * confidence
            + _W_FORECAST * forecast_eff,
            1,
        )
        scored.append(PrioritizedInsight(
            metric=metric,
            observation=getattr(ins, "observation", ""),
            recommendation=getattr(ins, "recommendation", ""),
            severity=getattr(ins, "severity", "medium"),
            category=getattr(ins, "category", "general"),
            polarity=getattr(ins, "polarity", "neutral"),
            magnitude_pct=getattr(ins, "magnitude_pct", None),
            priority=InsightPriority(
                business_impact=round(impact, 1),
                strategic_importance=round(strategic, 1),
                confidence=confidence,
                forecast_effect=round(forecast_eff, 1),
                score=score,
            ),
            insight=ins,
        ))

    # Sort by score desc; deterministic tie-break by severity rank then metric name.
    sev_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    scored.sort(key=lambda p: (-p.priority.score, sev_order.get(p.severity, 2), p.metric))
    for i, p in enumerate(scored, start=1):
        p.priority.rank = i
    return scored


# ── Component scorers ────────────────────────────────────────────────────────

def _business_impact(ins) -> float:
    """Magnitude of the move × business severity — how much this changes the picture."""
    sev = _SEVERITY_WEIGHT.get(getattr(ins, "severity", "medium"), 45.0)
    mag_pct = abs(getattr(ins, "magnitude_pct", 0) or 0)
    mag = min(mag_pct, 50.0) / 50.0 * 100.0          # 50%+ move ⇒ full magnitude score
    return 0.6 * sev + 0.4 * mag


def _strategic_importance(metric: str, category: str, ranking) -> float:
    """The metric's decision-relevance — its role, NOT whether the column exists."""
    if ranking is not None:
        prof = _match_profile(ranking, metric)
        if prof is not None:
            return float(getattr(prof, "importance_score", 50.0))
    return _CATEGORY_STRATEGIC.get(category, 45.0)


def _forecast_effect(metric: str, category: str, forecasts: dict) -> float:
    """How much the forward view amplifies this insight: a quality forecast projecting a
    material move scores high; no forecast on the metric scores zero (unless the insight is
    itself a forecast insight, which gets a moderate floor)."""
    fc = _match_forecast(forecasts, metric)
    if fc is not None:
        quality = _FORECAST_QUALITY.get(getattr(fc, "quality_label", "low"), 30.0)
        proj = abs(getattr(fc, "projected_growth_pct", 0) or 0)
        proj_boost = min(proj, 30.0) / 30.0 * 30.0   # up to +30 for a strong projected move
        return min(quality * 0.7 + proj_boost, 100.0)
    if category == "forecast":
        return 60.0
    return 0.0


# ── Name matching (humanized insight.metric ↔ raw model/forecast names) ───────

def _norm(name: str) -> str:
    name = re.sub(r"([a-z])([A-Z])", r"\1 \2", name or "")
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _match_profile(ranking, metric: str):
    prof = ranking.profile(metric)
    if prof is not None:
        return prof
    target = _norm(metric)
    for p in getattr(ranking, "profiles", []):
        if _norm(getattr(p, "name", "")) == target:
            return p
    return None


def _match_forecast(forecasts: dict, metric: str):
    if metric in forecasts:
        return forecasts[metric]
    target = _norm(metric)
    for k, v in forecasts.items():
        if _norm(k) == target:
            return v
    return None
