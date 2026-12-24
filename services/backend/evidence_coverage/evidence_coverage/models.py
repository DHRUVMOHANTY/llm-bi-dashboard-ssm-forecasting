"""
Evidence Coverage Sprint — contracts.

Plain dataclasses only — no computation lives here (mirrors ``executive_metric_intelligence.
models`` / ``business_plausibility.models``).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class MetricEvidence:
    """Everything the Evidence Coverage engine could compute for ONE candidate metric.

    ``forecast``/``drivers``/``risks``/``recommendations`` are populated with the SAME objects
    the narrow, render-facing engines already produce for the headline metric — computed here for
    a wider candidate set. A ``None``/empty field means the underlying engine genuinely found
    nothing supportable for this metric (materiality gate, insufficient history, non-decomposable
    dimension, …) — never a placeholder. ``forecast_unavailable_reason`` carries that engine's own
    explanation whenever a forecast was attempted but not renderable.
    """
    metric: str
    forecast: Any | None = None                      # ForecastResult | None
    forecast_unavailable_reason: str | None = None
    drivers: list = field(default_factory=list)       # list[driver_engine.models.Driver]
    risks: list = field(default_factory=list)         # list[risk_engine.models.Risk]
    recommendations: list = field(default_factory=list)  # list[recommendation_engine.models.Recommendation]

    def to_dict(self) -> dict:
        return {
            "metric": self.metric,
            "hasForecast": self.forecast is not None,
            "forecastUnavailableReason": self.forecast_unavailable_reason,
            "driverCount": len(self.drivers),
            "riskCount": len(self.risks),
            "recommendationCount": len(self.recommendations),
        }


@dataclass
class EvidenceCoverage:
    """The full Evidence Coverage result for one generation request.

    ``candidates`` — every metric considered (ranked, most-important first, up to ``cap``).
    ``by_metric`` — keyed by metric name, one :class:`MetricEvidence` each.

    NOT read by headline ranking (``metric_intelligence``, ``executive_metric_intelligence``) or
    by any dashboard/memo/presentation renderer — a deliberately inert, additive artifact per this
    sprint's explicit brief. A future sprint decides whether/how to wire it into ranking or
    rendering.
    """
    candidates: list[str] = field(default_factory=list)
    by_metric: dict[str, MetricEvidence] = field(default_factory=dict)
    cap: int = 0

    def to_dict(self) -> dict:
        return {
            "candidates": list(self.candidates), "cap": self.cap,
            "byMetric": {k: v.to_dict() for k, v in self.by_metric.items()},
        }
