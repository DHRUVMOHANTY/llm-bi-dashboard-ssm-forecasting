"""
Phase 27 S5 — the Recommendation Engine.

Turns each insight into a structured, evidence-backed Recommendation — the "so what, now
what" a partner writes under a findings page. Deterministic: the action, rationale, expected
impact, urgency, and confidence are all derived from the ExecutiveInsight, its ForecastResult,
and the narrative polarity. No LLM, and never generic advice — every recommendation names the
metric and is anchored to a quantitative signal (a magnitude and/or a forecast scenario).

  Input:  ExecutiveInsight (+ ForecastResult, + PolarityAssessment)
  Output: Recommendation { action, rationale, expected_impact, urgency, confidence }

This complements Phase 26 S5 (which produces the insight's *prose* recommendation sentence):
S5-of-27 produces the *structured* recommendation the surfaces render and rank.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .prioritization import _match_forecast

_URGENCY_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}
_RANK_URGENCY = {0: "low", 1: "medium", 2: "high", 3: "critical"}
_FORECAST_CONF = {"high": 0.9, "moderate": 0.6, "low": 0.35}


class Recommendation(BaseModel):
    """A structured, evidence-backed recommendation derived from one insight."""
    metric: str
    action: str                               # the imperative — what to do
    rationale: str                            # the evidence that justifies it (cites magnitude/forecast)
    expected_impact: str                      # what acting (or not) yields, tied to the forecast
    urgency: str = "medium"                   # critical | high | medium | low
    confidence: float = 0.5                   # 0–1
    confidence_label: str = "moderate"        # high | moderate | low
    category: str = "general"
    polarity: str = "neutral"


# ── Public API ─────────────────────────────────────────────────────────────────

_MATERIALITY_MAG = 3.0   # below this % magnitude, with no material forecast signal either, there
#                          isn't enough evidence to back a specific action (Sprint 1, Work Item 4).


def _has_sufficient_evidence(mag, forecast) -> bool:
    """A neutral/mixed insight only earns a recommendation when SOMETHING material backs it — a
    real magnitude move, or a forecast projecting one. Otherwise the only honest recommendation
    is "no action yet", not a fabricated generic one."""
    if isinstance(mag, (int, float)) and abs(mag) >= _MATERIALITY_MAG:
        return True
    if forecast is not None and getattr(forecast, "renderable", True):
        fdir = getattr(forecast, "projected_growth_pct", None)
        if isinstance(fdir, (int, float)) and abs(fdir) >= _MATERIALITY_MAG:
            return True
    return False


def build_recommendation(
    insight,
    *,
    forecast=None,
    polarity_assessment=None,
) -> Recommendation | None:
    """Build one structured Recommendation from an ExecutiveInsight (duck-typed).

    Args:
        insight:             ExecutiveInsight-like — needs .metric, .category, .polarity,
                             .severity, .confidence, .magnitude_pct.
        forecast:            optional ForecastResult for this metric — cited in impact/urgency.
        polarity_assessment: optional overall PolarityAssessment — tempers urgency so a single
                             soft negative in a broadly positive deck is not over-escalated.

    Returns ``None`` (Sprint 1, Work Item 4) when the insight is neutral/mixed AND has no material
    magnitude or forecast signal — there is no concrete action to recommend, so none is fabricated.
    ``build_recommendations`` drops these; callers should treat an all-``None`` batch the same as
    an honestly empty recommendation list.
    """
    metric = getattr(insight, "metric", "this metric") or "this metric"
    category = getattr(insight, "category", "general")
    polarity = getattr(insight, "polarity", "neutral")
    severity = getattr(insight, "severity", "medium")
    mag = getattr(insight, "magnitude_pct", None)
    base_conf = float(getattr(insight, "confidence", 0.5))

    if (polarity or "neutral") == "neutral" and not _has_sufficient_evidence(mag, forecast):
        return None

    urgency = _urgency(severity, polarity, forecast, polarity_assessment)
    confidence = _confidence(base_conf, forecast)
    action = _action(metric, category, polarity, mag)
    rationale = _rationale(metric, category, polarity, mag, forecast)
    expected = _expected_impact(metric, polarity, mag, forecast)

    return Recommendation(
        metric=metric,
        action=action,
        rationale=rationale,
        expected_impact=expected,
        urgency=urgency,
        confidence=round(confidence, 2),
        confidence_label=_conf_label(confidence),
        category=category,
        polarity=polarity,
    )


def build_recommendations(
    prioritized_insights: list,
    *,
    forecasts: dict | None = None,
    polarity_assessment=None,
) -> list[Recommendation]:
    """Build recommendations for a ranked list of insights, preserving rank order so the most
    important recommendation comes first. Accepts PrioritizedInsight (uses its `.insight`
    source) or raw ExecutiveInsight. Insights with insufficient evidence are dropped (Work Item 4)
    rather than padded with a generic placeholder — ``[]`` is a valid, honest answer."""
    forecasts = forecasts or {}
    out: list[Recommendation] = []
    for p in prioritized_insights:
        ins = getattr(p, "insight", None) or p          # PrioritizedInsight → source ExecutiveInsight
        fc = _match_forecast(forecasts, getattr(ins, "metric", ""))
        rec = build_recommendation(ins, forecast=fc, polarity_assessment=polarity_assessment)
        if rec is not None:
            out.append(rec)
    return out


# ── Urgency ──────────────────────────────────────────────────────────────────

def _urgency(severity, polarity, forecast, polarity_assessment) -> str:
    rank = _URGENCY_RANK.get(severity, 1)
    fdir = getattr(forecast, "projected_growth_pct", None) if forecast is not None else None

    if polarity == "negative":
        # A deteriorating forecast on a declining metric escalates the urgency.
        if forecast is not None and (fdir or 0) < 0:
            rank += 1
    elif polarity == "positive":
        # Upside is rarely an emergency — cap at high so opportunities don't read as crises.
        rank = min(rank, 2)

    # Temper: in a broadly positive deck, a non-critical item should not scream.
    overall = _overall_polarity(polarity_assessment)
    if overall == "positive" and severity != "critical":
        rank = min(rank, _URGENCY_RANK["high"])

    return _RANK_URGENCY[max(0, min(rank, 3))]


def _overall_polarity(pa) -> str | None:
    if pa is None:
        return None
    p = getattr(pa, "polarity", None)
    return getattr(p, "value", p)


# ── Confidence ───────────────────────────────────────────────────────────────

def _confidence(base_conf: float, forecast) -> float:
    if forecast is not None:
        fq = _FORECAST_CONF.get(getattr(forecast, "quality_label", "low"), 0.35)
        return max(0.0, min(0.6 * base_conf + 0.4 * fq, 1.0))
    return max(0.0, min(base_conf, 1.0))


def _conf_label(c: float) -> str:
    if c >= 0.7:
        return "high"
    if c >= 0.45:
        return "moderate"
    return "low"


# ── Action (the imperative) ──────────────────────────────────────────────────

def _band(mag) -> str:
    m = abs(mag or 0)
    if m >= 15:
        return "significant"
    if m >= 5:
        return "notable"
    return "marginal"


def _pct(mag) -> str:
    return f"{abs(mag):.1f}%" if isinstance(mag, (int, float)) else ""


def _action(metric, category, polarity, mag) -> str:
    band = _band(mag)
    pct = _pct(mag)

    if category == "forecast":
        if polarity == "negative":
            return (f"Treat the {metric} forecast as an early warning: build contingency against "
                    f"the worst-case bound and set tracking checkpoints at each forecast period.")
        return (f"Adopt the {metric} forecast as the base planning scenario and pre-commit "
                f"capacity to capture the projected upside.")

    if polarity == "negative":
        if band == "significant":
            return (f"Commission a root-cause review of {metric}: segment the {pct} decline by "
                    f"channel and region, identify the top 3 recovery levers, and present a "
                    f"90-day turnaround plan at the next leadership review.")
        if band == "notable":
            return (f"Stand up a targeted recovery plan for {metric} this cycle — root-cause the "
                    f"highest-impact segments and commit measurable milestones before the next review.")
        return (f"Add {metric} to the executive watch list and investigate its early-stage drivers "
                f"before the {pct or 'soft'} movement becomes structurally entrenched.")

    if polarity == "positive":
        if band == "significant":
            return (f"Double down on the segments driving {metric}'s {pct} gain — fund capacity and "
                    f"lock in the conditions producing it before competitors respond.")
        if band == "notable":
            return (f"Reinforce the top contributors to {metric} and protect the conditions enabling "
                    f"this {pct} performance.")
        return (f"Hold the {metric} trajectory and use this stable window to invest in the next "
                f"growth lever.")

    # neutral / mixed
    return (f"Monitor {metric} for directional confirmation before committing resources — the "
            f"signal is not yet decisive enough to act on.")


# ── Rationale (the evidence) ─────────────────────────────────────────────────

# Work Item 6 — a one-clause strategic implication keyed on already-known category/polarity
# signals (no new lookup, no LLM), so the rationale states WHY the move matters, not just that
# it happened ("Payroll rose 8%" → "...increasing pressure on operating margin if productivity
# does not keep pace" rather than a bare restatement of the stat).
_IMPLICATION = {
    ("cost", "positive"): "increasing pressure on operating margin if productivity does not keep pace",
    ("cost", "negative"): "easing pressure on operating margin",
    ("risk", "negative"): "increasing exposure to the underlying risk driver",
    ("risk", "positive"): "reducing exposure to the underlying risk driver",
    ("growth", "positive"): "reinforcing the business's core growth engine",
    ("growth", "negative"): "weakening the business's core growth engine",
    ("general", "positive"): "strengthening the broader performance base",
    ("general", "negative"): "putting pressure on the broader performance base",
}


def _implication(category, polarity, mag) -> str:
    if not isinstance(mag, (int, float)) or abs(mag) < _MATERIALITY_MAG:
        return ""
    clause = _IMPLICATION.get((category, polarity))
    return f" This matters strategically: it is {clause}." if clause else ""


def _rationale(metric, category, polarity, mag, forecast) -> str:
    pct = _pct(mag)
    if isinstance(mag, (int, float)) and abs(mag) > 0.05:
        verb = "rose" if mag >= 0 else "fell"
        base = f"{metric} {verb} {pct} year-over-year"
    else:
        base = f"{metric} shows a {polarity or 'notable'} movement from its baseline"

    implication = _implication(category, polarity, mag)
    fclause = _forecast_clause(forecast)
    if fclause:
        return f"{base}, and {fclause}.{implication}"
    return f"{base} — a signal material enough to warrant a decision.{implication}"


def _forecast_clause(forecast) -> str:
    if forecast is None or not getattr(forecast, "renderable", True):
        return ""
    fdir = getattr(forecast, "projected_growth_pct", None)
    horizon = getattr(forecast, "horizon", 12)
    grain = getattr(forecast, "grain", "month")
    quality = getattr(forecast, "quality_label", "low")
    if isinstance(fdir, (int, float)):
        direction = "continued growth" if fdir >= 0 else "further decline"
        return (f"the forecast projects {direction} of {abs(fdir):.1f}% over the next "
                f"{horizon} {grain}s ({quality} confidence)")
    return f"the forecast extends this trajectory over the next {horizon} {grain}s ({quality} confidence)"


# ── Expected impact (the stakes, tied to the forecast scenario) ───────────────

def _expected_impact(metric, polarity, mag, forecast) -> str:
    pct = _pct(mag)
    worst = getattr(forecast, "scenario_worst", None) if forecast is not None else None
    best = getattr(forecast, "scenario_best", None) if forecast is not None else None

    if polarity == "negative":
        if worst is not None:
            return (f"Left unaddressed, the trajectory points toward {_fmt(worst, metric)}; acting "
                    f"now can arrest the {pct or 'current'} decline and protect the plan.")
        return (f"Unaddressed, this {pct or 'decline'} compounds each period and narrows the window "
                f"for cost-effective corrective action.")

    if polarity == "positive":
        if best is not None:
            return (f"Sustaining momentum tracks toward {_fmt(best, metric)}; capturing it converts "
                    f"the {pct or 'current'} gain into durable upside in the annual plan.")
        return (f"Sustained, this {pct or 'gain'} strengthens the performance base heading into the "
                f"next planning cycle and creates room for strategic investment.")

    return (f"Acting on early confirmation positions the business ahead of the move; waiting cedes "
            f"the initiative on {metric}.")


def _fmt(v: float, metric: str) -> str:
    """Currency/count heuristic formatter (mirrors executive_insight._format_value)."""
    if v is None:
        return "the projected bound"
    m = metric.lower()
    currency = any(k in m for k in ("revenue", "sales", "profit", "margin", "price", "cost", "income"))
    if abs(v) >= 1_000_000:
        return (f"${v/1_000_000:.1f}M" if currency else f"{v/1_000_000:.1f}M")
    if abs(v) >= 1_000:
        return (f"${v/1_000:.0f}K" if currency else f"{v/1_000:.0f}K")
    return (f"${v:.0f}" if currency else f"{v:.0f}")
