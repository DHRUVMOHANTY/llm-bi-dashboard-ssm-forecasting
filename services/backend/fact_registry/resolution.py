"""
Phase 34.5.1 — Canonical value selection.

When the same (metric, context) appears with different values across surfaces, pick the
ONE authoritative value. Priority follows the spec: a value computed by an authoritative
registry beats a surface-local recompute.

  1. MetricContextRegistry / Figure Registry   (rank 5)
  2. Forecast Registry                          (rank 4)
  3. Dashboard (consumes the canonical engines)  (rank 3)
  4. Presentation                                (rank 2)
  5. Memo (surface-local prose recompute = the +22.5% bug)  (rank 1)

Resolution is pure: it reads a populated FactRegistry and returns the canonical fact per
(metric, context) plus the list of suppressed (losing) appearances.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from trust_layer.metric_context_registry import MetricContext

from .models import Fact, FactRegistry

_SOURCE_RANK = {
    "figure_registry": 5, "metric_context_registry": 5, "canonical": 5,
    "forecast_registry": 4, "forecast": 4,
    "dashboard": 3, "presentation": 2, "memo": 1, "": 0,
}


def _authority(f: Fact) -> tuple[float, int]:
    """Higher = more authoritative. Confidence first, then source rank."""
    return (f.confidence, _SOURCE_RANK.get(f.source, 0))


def _tolerance(f: Fact) -> float:
    return 0.5 if f.unit == "%" else max(abs(f.value), 1.0) * 0.02


def select_canonical(facts: list[Fact]) -> Fact:
    """The single authoritative fact among appearances of one (metric, context)."""
    return max(facts, key=_authority)


@dataclass
class Resolution:
    """The canonical truth for a package + what was overruled."""
    canonical: dict[tuple[str, MetricContext], Fact] = field(default_factory=dict)
    suppressed: list[Fact] = field(default_factory=list)

    def fact_for(self, metric: str, context: MetricContext) -> Fact | None:
        return self.canonical.get((metric.strip().lower(), context))

    def value_for(self, metric: str, context: MetricContext) -> float | None:
        f = self.fact_for(metric, context)
        return f.value if f else None

    @property
    def suppressed_metrics(self) -> list[str]:
        seen: list[str] = []
        for f in self.suppressed:
            if f.metric not in seen:
                seen.append(f.metric)
        return seen

    def to_dict(self) -> dict:
        return {
            "canonical": {f"{m}|{c.value}": f.signature for (m, c), f in self.canonical.items()},
            "suppressed": [f.signature for f in self.suppressed],
        }


def resolve(registry: FactRegistry) -> Resolution:
    """Reduce every (metric, context) bucket to one canonical fact."""
    res = Resolution()
    for key, facts in registry.by_key().items():
        winner = select_canonical(facts)
        res.canonical[key] = winner
        for f in facts:
            if f is winner:
                continue
            if abs(f.value - winner.value) > _tolerance(f):
                res.suppressed.append(f)
    return res
