"""
Phase 32 S1 — Strategic Scoring Engine.

Scores each finding by what a board member actually cares about, not by metric magnitude.

  score = 0.30 * impact
        + 0.25 * dependency
        + 0.20 * forward_looking
        + 0.15 * actionability
        + 0.10 * novelty

Each dimension: 0–10.

Deterministic, evidence-backed. If the signal is "Revenue is $3.2M" (a raw observation),
it scores low. If the signal is "Revenue depends entirely on one dimension that is now
decelerating", it scores high.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class StrategicScore:
    """Five-dimension strategic importance score for a single finding."""
    impact: float           # how materially could this affect the business? (0-10)
    dependency: float       # does performance rely on a small number of factors? (0-10)
    forward_looking: float  # does this signal threaten or project FUTURE state? (0-10)
    actionability: float    # can leadership meaningfully act on this? (0-10)
    novelty: float          # is this non-obvious to a typical executive? (0-10)

    @property
    def total(self) -> float:
        return round(
            0.30 * self.impact
            + 0.25 * self.dependency
            + 0.20 * self.forward_looking
            + 0.15 * self.actionability
            + 0.10 * self.novelty,
            3,
        )

    def to_dict(self) -> dict:
        return {
            "impact": round(self.impact, 2),
            "dependency": round(self.dependency, 2),
            "forwardLooking": round(self.forward_looking, 2),
            "actionability": round(self.actionability, 2),
            "novelty": round(self.novelty, 2),
            "total": self.total,
        }


# ── Severity normalisation ────────────────────────────────────────────────────────

_SEV_LABEL_MAP = {"high": 0.75, "moderate": 0.5, "low": 0.25, "critical": 0.95}


def _numeric_severity(obj: dict | object) -> float:
    """Coerce severity to a 0-1 float — handles both numeric and label forms."""
    if isinstance(obj, dict):
        sev = obj.get("severity") or obj.get("score") or 0.5
    else:
        sev = getattr(obj, "severity", None) or getattr(obj, "score", None) or 0.5
    if isinstance(sev, str):
        return _SEV_LABEL_MAP.get(sev.lower(), 0.5)
    return min(1.0, float(sev))


# ── Dimension scorers ─────────────────────────────────────────────────────────────

def _impact(risk_type: str | None, severity: float, contribution_pct: float | None) -> float:
    """
    Impact = how much could this finding materially harm the business?

    HIGH: revenue concentration, customer concentration, margin collapse,
          demand deterioration, forecast decline, dependency risks.
    LOW:  rankings, descriptive facts, "top category" observations.
    """
    if risk_type == "compound":
        return min(10.0, 8.0 + severity * 2.0)
    if risk_type == "dependency":
        return min(10.0, 7.0 + severity * 3.0)
    if risk_type == "concentration":
        pct = contribution_pct or 50.0
        # ≥75% single-factor dependency is near-catastrophic exposure
        return min(10.0, 4.0 + (pct / 100.0) * 6.0)
    if risk_type == "deceleration":
        return min(10.0, 6.0 + severity * 3.0)
    if risk_type == "forecast":
        return min(10.0, 5.5 + severity * 3.5)
    if risk_type == "volatility":
        return min(10.0, 3.0 + severity * 4.0)
    if risk_type == "confidence":
        return min(10.0, 2.0 + severity * 4.0)
    # Directional driver (growth/decline) — less strategic than a structural risk
    if risk_type in ("growth", "decline"):
        return min(6.0, 3.0 + severity * 3.0)
    # concentration / volume / rate driver type (not a risk type)
    if risk_type in ("concentration",):
        pct = contribution_pct or 50.0
        return min(9.0, 4.0 + (pct / 100.0) * 5.0)
    if risk_type in ("volume", "rate"):
        return min(7.0, 3.5 + severity * 3.5)
    # Pure descriptive observation
    return min(3.0, max(1.0, severity * 3.0))


def _dependency_dim(risk_type: str | None, has_dep_link: bool, contribution_pct: float | None) -> float:
    """
    Dependency = does the business disproportionately rely on a small number of factors?

    This is one of the strongest strategic signals. A business whose Revenue growth
    is driven 80% by one geography is structurally fragile — even if the numbers
    look good today.
    """
    if risk_type == "compound":
        return 8.5
    if risk_type == "dependency":
        return 9.0
    if risk_type == "concentration":
        pct = contribution_pct or 50.0
        if pct >= 75.0:
            return 8.0
        if pct >= 60.0:
            return 6.5
        return 4.5
    if has_dep_link:
        return 5.5
    if risk_type in ("volume", "rate"):
        return 4.0   # PVM split is a form of dependency on one lever
    return 1.0


def _forward_looking(risk_type: str | None, has_forecast: bool, forecast_growth: float | None,
                     is_compound: bool) -> float:
    """
    Forward-looking = is this signal about the FUTURE, not just the past?

    HIGH: forecast deterioration, emerging concentration, worsening trend, deceleration.
    LOW:  purely historical observations with no forward projection.
    """
    if is_compound:
        return 9.0
    if risk_type == "deceleration":
        gap = abs(forecast_growth or 0.0)
        return min(10.0, 6.5 + (gap / 100.0) * 3.5)
    if risk_type == "dependency" and has_forecast:
        if forecast_growth is not None and forecast_growth < 0:
            return 9.5  # depends on something that's now declining
        return 7.0
    if risk_type == "forecast":
        return min(9.0, 7.0 + (abs(forecast_growth or 0.0) / 100.0) * 2.0)
    if risk_type == "concentration" and has_forecast:
        return 6.0
    if has_forecast:
        return 4.5
    return 1.5  # purely historical — board members discount this heavily


def _actionability(urgency: str | None, has_rec: bool, risk_type: str | None) -> float:
    """
    Actionability = can leadership act on this insight?

    HIGH: concrete diversification, pricing, retention, expansion moves.
    LOW:  informational observations with no clear lever.
    """
    if not has_rec and risk_type is None:
        return 1.5
    urgency_scores = {"critical": 10.0, "high": 8.0, "moderate": 5.5, "low": 3.0}
    base = urgency_scores.get((urgency or "").lower(), 3.0) if has_rec else 3.5
    # Structural risk types have well-defined action paths (diversification, etc.)
    if risk_type in ("concentration", "dependency", "deceleration", "compound"):
        base = max(base, 6.5)
    return min(10.0, base)


def _novelty(risk_type: str | None, driver_type: str | None, contribution_pct: float | None) -> float:
    """
    Novelty = is this surprising or non-obvious to a typical executive?

    HIGH: hidden dependencies, structural shifts, unexpected concentrations.
    LOW:  "Revenue is our largest metric", restatements of visible KPIs.
    """
    if risk_type == "compound":
        return 8.5   # cross-signal reasoning is inherently non-obvious
    if risk_type == "dependency":
        return 9.0   # explicitly naming what the business relies on is rare
    if driver_type == "concentration" or risk_type == "concentration":
        pct = contribution_pct or 50.0
        if pct >= 75.0:
            return 7.0   # extreme concentration is surprising
        return 5.5
    if risk_type == "deceleration":
        return 4.5   # mildly surprising — good surface numbers can hide decel
    if risk_type in ("forecast", "volatility"):
        return 4.0
    if driver_type in ("volume", "rate"):
        return 4.0   # PVM analysis is non-obvious to non-finance executives
    return 2.0       # metric restatement or top-N ranking


# ── Public API ────────────────────────────────────────────────────────────────────

def score_risk(
    risk: dict | object,
    *,
    has_dep_link: bool = False,
    has_rec: bool = False,
    urgency: str | None = None,
    forecast_growth: float | None = None,
) -> StrategicScore:
    """Score a risk dict (from _risk_view) or a raw Risk object."""
    def g(attr):
        return risk.get(attr) if isinstance(risk, dict) else getattr(risk, attr, None)

    risk_type = g("type")
    severity = _numeric_severity(risk)
    contribution_pct = g("contribution_pct") or g("contributionPct")
    is_compound = risk_type == "compound"

    return StrategicScore(
        impact=_impact(risk_type, severity, contribution_pct),
        dependency=_dependency_dim(risk_type, has_dep_link, contribution_pct),
        forward_looking=_forward_looking(risk_type, forecast_growth is not None,
                                         forecast_growth, is_compound),
        actionability=_actionability(urgency, has_rec, risk_type),
        novelty=_novelty(risk_type, None, contribution_pct),
    )


def score_driver(
    driver: dict | object,
    *,
    has_forecast: bool = False,
    forecast_growth: float | None = None,
    has_rec: bool = False,
    urgency: str | None = None,
) -> StrategicScore:
    """Score a driver dict (from _driver_view) or a raw Driver object."""
    def g(attr):
        return driver.get(attr) if isinstance(driver, dict) else getattr(driver, attr, None)

    driver_type = g("type") or g("driver_type")
    contribution_pct = g("contributionPct") or g("contribution_pct")
    # Use contribution_pct as a proxy for severity (no separate severity field on drivers)
    severity = min(1.0, float(contribution_pct or 50.0) / 100.0)
    is_compound = False

    return StrategicScore(
        impact=_impact(driver_type, severity, contribution_pct),
        dependency=_dependency_dim(driver_type, False, contribution_pct),
        forward_looking=_forward_looking(driver_type, has_forecast, forecast_growth, is_compound),
        actionability=_actionability(urgency, has_rec, driver_type),
        novelty=_novelty(None, driver_type, contribution_pct),
    )


def score_observation(signal, *, has_forecast: bool = False, forecast_growth: float | None = None) -> StrategicScore:
    """Score a BusinessSignal — lowest tier, purely observational unless it has a forecast."""
    delta = getattr(signal, "delta_pct", None)
    severity = min(1.0, abs(delta or 0.0) / 50.0)  # ±50% → severity=1.0; flat→0
    return StrategicScore(
        impact=_impact(None, severity, None),
        dependency=1.0,
        forward_looking=_forward_looking(None, has_forecast, forecast_growth, False),
        actionability=1.5,
        novelty=2.0,
    )
