"""
Phase 29B.2 — the Risk model.

A Risk is an evidence-backed threat to FUTURE performance, derived only from observed
intelligence (drivers, forecasts, forecast confidence, time signals). It is never a generic
business concern ("market conditions", "competition") and never a restatement of a raw metric.
Every risk carries the evidence that justifies it, so an executive can audit the reasoning.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

# The six observable risk archetypes. Anything not reducible to one of these is, by policy,
# not a risk this engine will emit (no fabricated / generic risks).
RiskType = str  # concentration | forecast | deceleration | dependency | volatility | confidence


class Risk(BaseModel):
    """One evidence-backed risk to future performance.

    Fields
    ------
    title         Executive-readable risk headline.
    type          One of the six observable risk archetypes.
    severity      0–1 — how much future performance is threatened (magnitude of exposure).
    severity_label low | moderate | high (derived from `severity`).
    confidence    0–1 — how strongly the evidence supports the risk existing.
    score         severity × confidence — the materiality used to rank and gate.
    evidence      The observed facts (driver explanations, figures) that justify the risk.
    impact        What happens to future performance if the risk materialises.
    mitigation    A concrete, data-grounded action to reduce the exposure.
    timeframe     The horizon over which the risk plays out (tied to the forecast horizon).
    metric        The strategic metric the risk threatens.
    driver_ref    The driver / dimension value the risk is anchored to (explainability link).
    business_context  Phase 65A — additive, read-only authored context from the Narrative Adapter
                      (None when the adapter is unavailable or the metric is unauthored).
    """
    title: str
    type: RiskType
    severity: float
    severity_label: str = "moderate"
    confidence: float = 0.6
    score: float = 0.0
    evidence: list[str] = Field(default_factory=list)
    impact: str = ""
    mitigation: str = ""
    timeframe: str = ""
    metric: str | None = None
    driver_ref: str | None = None
    business_context: dict | None = None
