"""
Phase 26 S6 — Forecast Narrative: scenario-based prose blocks per metric.

For each ForecastResult in AnalyticsBundle.forecasts, produces a ForecastNarrative with
base / best / worst scenario prose and an honest confidence statement.  Archetype-aware
tone ensures the narrative matches the deck register:
  growth_story → accelerating / outperformance language
  risk_alert   → contingency / stress-test language
  turnaround   → recovery-window urgency
  None         → neutral consulting default

All prose is deterministic — the LLM never touches this output.

Usage:
  from enterprise_narrative.forecast_narrative import (
      ForecastNarrative, build_forecast_narrative, build_forecast_narratives
  )
  narratives = build_forecast_narratives(bundle.forecasts, archetype_id=bundle.archetype_id)
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    from enterprise_narrative.forecast_orchestrator import ForecastResult


# ── Model ─────────────────────────────────────────────────────────────────────

class ForecastNarrative(BaseModel):
    """Scenario-based forecast prose for one metric — slide-ready, archetype-aware."""
    metric: str
    headline: str                   # one sentence; suitable for slide caption
    base_case: str                  # central projection narrative
    best_case: str                  # upper confidence bound narrative
    worst_case: str                 # lower confidence bound narrative
    confidence_statement: str       # honest qualification of the projection
    renderable: bool = False        # mirrors ForecastResult.renderable
    archetype_id: str | None = None


# ── Public API ────────────────────────────────────────────────────────────────

def build_forecast_narrative(
    result: "ForecastResult",
    *,
    archetype_id: str | None = None,
) -> ForecastNarrative:
    """Build a ForecastNarrative from one ForecastResult.

    Duck-typed over ForecastResult via getattr so non-ForecastResult objects
    (e.g. test stubs) produce a non-renderable ForecastNarrative gracefully.

    Non-renderable results still return a ForecastNarrative (renderable=False) with
    minimal honest prose — consumers decide whether to display it.
    """
    metric = getattr(result, "measure", "") or "this metric"
    renderable = getattr(result, "renderable", False)

    if not renderable:
        return ForecastNarrative(
            metric=metric,
            headline=f"{metric} forecast data is insufficient for a reliable projection.",
            base_case="Insufficient historical data to generate a reliable base-case projection.",
            best_case=(
                "Best-case scenario unavailable — "
                "data quality is below the projection threshold."
            ),
            worst_case=(
                "Worst-case scenario unavailable — "
                "data quality is below the projection threshold."
            ),
            confidence_statement=(
                "Forecast confidence is low — "
                "this projection should not drive planning decisions."
            ),
            renderable=False,
            archetype_id=archetype_id,
        )

    growth_pct = getattr(result, "projected_growth_pct", None)
    proj_val = getattr(result, "projected_value", None)
    horizon = getattr(result, "horizon", 12)
    grain = getattr(result, "grain", "month")
    quality_label = getattr(result, "quality_label", "low")
    history_points = getattr(result, "history_points", 0)
    scenario_best = getattr(result, "scenario_best", None)
    scenario_worst = getattr(result, "scenario_worst", None)

    return ForecastNarrative(
        metric=metric,
        headline=_headline(metric, growth_pct, horizon, grain, archetype_id),
        base_case=_base_case(metric, growth_pct, proj_val, horizon, grain, archetype_id),
        best_case=_best_case(metric, scenario_best, growth_pct, archetype_id),
        worst_case=_worst_case(metric, scenario_worst, growth_pct, archetype_id),
        confidence_statement=_confidence_statement(quality_label, history_points, archetype_id),
        renderable=True,
        archetype_id=archetype_id,
    )


def build_forecast_narratives(
    forecasts: "dict[str, ForecastResult]",
    *,
    archetype_id: str | None = None,
) -> "dict[str, ForecastNarrative]":
    """Build a ForecastNarrative for every metric in the forecasts dict."""
    return {
        metric: build_forecast_narrative(result, archetype_id=archetype_id)
        for metric, result in forecasts.items()
    }


# ── Value formatter ───────────────────────────────────────────────────────────

def _fmt_val(v: float | None, metric: str) -> str:
    if v is None:
        return "the projected level"
    m_lower = metric.lower()
    is_currency = any(
        k in m_lower
        for k in ("revenue", "sales", "profit", "margin", "price", "cost", "income")
    )
    if is_currency:
        if abs(v) >= 1_000_000:
            return f"${v / 1_000_000:.1f}M"
        if abs(v) >= 1_000:
            return f"${v / 1_000:.0f}K"
        return f"${v:.0f}"
    if abs(v) >= 1_000_000:
        return f"{v / 1_000_000:.1f}M"
    if abs(v) >= 1_000:
        return f"{v / 1_000:.0f}K"
    return f"{v:.0f}"


def _pct_str(pct: float | None) -> str:
    if pct is None:
        return ""
    return f"{abs(pct):.1f}%"


def _horizon_phrase(horizon: int, grain: str) -> str:
    return f"the next {horizon} {grain}s"


# ── Prose builders ────────────────────────────────────────────────────────────

def _headline(metric, growth_pct, horizon, grain, archetype_id) -> str:
    hp = _horizon_phrase(horizon, grain)
    if growth_pct is None:
        return f"{metric} is forecast over {hp}."
    pct = _pct_str(growth_pct)
    if growth_pct >= 0:
        if archetype_id == "growth_story":
            return (f"{metric} is on track to grow {pct} over {hp}"
                    f", sustaining the year's momentum into the forecast window.")
        if archetype_id == "risk_alert":
            return (f"{metric} projects {pct} growth over {hp}"
                    f" — the forecast assumes current momentum holds without disruption.")
        return f"{metric} is projected to grow {pct} over {hp}."
    else:
        if archetype_id == "turnaround":
            return (f"{metric} is projected to decline {pct} over {hp}"
                    f" — a trajectory the turnaround plan must reverse.")
        if archetype_id == "risk_alert":
            return (f"{metric} is projected to decline {pct} over {hp}"
                    f" — a material headwind requiring active intervention.")
        return f"{metric} is projected to decline {pct} over {hp}."


def _base_case(metric, growth_pct, proj_val, horizon, grain, archetype_id) -> str:
    hp = _horizon_phrase(horizon, grain)
    val_str = _fmt_val(proj_val, metric) if proj_val is not None else None
    pct = _pct_str(growth_pct)

    if growth_pct is None or growth_pct >= 0:
        val_phrase = f", with {metric} reaching {val_str} at the horizon" if val_str else ""
        pct_phrase = f" {pct}" if pct else ""
        if archetype_id == "growth_story":
            return (f"The base-case projection confirms the growth trajectory over {hp}{val_phrase}. "
                    "Mamba SSM models sustained historical momentum as the primary driver — "
                    "this is the most likely outcome absent an exogenous disruption.")
        if archetype_id == "risk_alert" and growth_pct is not None and growth_pct >= 0:
            return (f"The base-case projects{pct_phrase} growth over {hp}{val_phrase}. "
                    "Validate whether this assumes margin health holds — "
                    "the model captures volume trend, not unit economics.")
        return (f"The base-case projection points to{pct_phrase} growth over {hp}{val_phrase}. "
                "This reflects sustained historical trend momentum as modelled by Mamba SSM.")
    else:
        val_phrase = f", putting {metric} at {val_str} at the horizon" if val_str else ""
        if archetype_id == "turnaround":
            return (f"The base-case projection calls for continued decline over {hp}{val_phrase}. "
                    "This assumes no structural intervention — beating this scenario requires "
                    "executing on the recovery plan before the period midpoint.")
        if archetype_id == "risk_alert":
            return (f"The base-case projection calls for continued decline over {hp}{val_phrase}. "
                    "Stress-test the worst-case bound in financial planning — "
                    "the base case is not the floor.")
        return (f"The base-case projection calls for a continued decline over {hp}{val_phrase}. "
                "This assumes no structural change to current trend drivers.")


def _best_case(metric, scenario_best, growth_pct, archetype_id) -> str:
    if scenario_best is None:
        return (f"Best-case scenario data is unavailable for {metric}. "
                "Use the central projection as the planning upper bound.")
    val_str = _fmt_val(scenario_best, metric)
    if growth_pct is None or growth_pct >= 0:
        if archetype_id == "growth_story":
            return (f"In the best-case scenario, {metric} reaches {val_str} at the horizon — "
                    "an outperformance scenario that opens capacity for accelerated investment "
                    "and market expansion.")
        if archetype_id == "risk_alert":
            return (f"In the best-case scenario, {metric} reaches {val_str} at the horizon. "
                    "This bound should not drive resource commitments until two consecutive "
                    "periods confirm the upside trend.")
        return (f"In the best-case scenario, {metric} reaches {val_str} at the horizon — "
                "a scenario that assumes momentum acceleration or favourable market conditions.")
    else:
        if archetype_id == "turnaround":
            return (f"The best-case scenario puts {metric} at {val_str} at the horizon — "
                    "confirming that recovery is achievable within the forecast window "
                    "if the turnaround plan executes on schedule.")
        return (f"The best-case scenario puts {metric} at {val_str} at the horizon — "
                "the upper bound if early recovery measures gain traction.")


def _worst_case(metric, scenario_worst, growth_pct, archetype_id) -> str:
    if scenario_worst is None:
        return (f"Worst-case scenario data is unavailable for {metric}. "
                "Use the central projection as the planning lower bound.")
    val_str = _fmt_val(scenario_worst, metric)
    if growth_pct is None or growth_pct >= 0:
        if archetype_id == "risk_alert":
            return (f"In the worst-case scenario, {metric} falls to {val_str}. "
                    "Contingency plans must be scenario-tested against this bound "
                    "before finalising investment commitments.")
        return (f"In the worst-case scenario, {metric} falls to {val_str}. "
                "Build contingency for this scenario in financial planning.")
    else:
        if archetype_id in ("risk_alert", "turnaround"):
            return (f"The worst-case scenario puts {metric} at {val_str} — "
                    "a level that underscores the urgency of decisive intervention "
                    "before the trend becomes structurally entrenched.")
        return (f"The worst-case scenario puts {metric} at {val_str} — "
                "a level requiring immediate corrective action if leading indicators "
                "trend toward this bound.")


def _confidence_statement(quality_label, history_points, archetype_id) -> str:
    hp = f"{history_points} period{'s' if history_points != 1 else ''} of history"
    if quality_label == "high":
        return (f"Forecast confidence is high — {hp} support this projection. "
                "Use it as a reliable planning anchor.")
    if quality_label == "moderate":
        if archetype_id == "risk_alert":
            return (f"Forecast confidence is moderate ({hp}). "
                    "Treat the bounds as planning anchors, not targets — "
                    "stress-test the worst case before committing resources.")
        return (f"Forecast confidence is moderate — {hp} provide a directional view. "
                "Treat the scenario bounds as planning anchors, not firm targets.")
    return (f"Forecast confidence is low ({hp}). "
            "This projection is directional only — "
            "do not use it as the sole basis for capital or headcount decisions.")
