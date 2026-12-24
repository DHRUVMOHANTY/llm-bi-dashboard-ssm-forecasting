"""
Phase 40 — CanonicalFact + CanonicalFactStore.

One resolved fact per metric: the headline value, the ONE YoY (sign + magnitude), the derived
direction, the confidence, and any analytics warning. This is a TYPED VIEW over the existing
Figure Registry (intelligence_layer.figures) — NOT a fourth source of truth. The Figure Registry
already resolves the canonical YoY from the time-signal finding (excluding contribution shares);
this layer adds the `direction` band and a clean lookup surface for the narrative engines.

The contract: a narrative engine reads CanonicalFact.magnitude_pct / .direction and NEVER its own
recomputation. The store is the single answer to "did this metric go up, down, or stay flat, and
by how much?"
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# directions
UP, DOWN, STABLE, UNKNOWN = "up", "down", "stable", "unknown"

# a move smaller than this (in pp) is "stable" — neither growth nor decline. Dataset-agnostic.
STABLE_BAND_PCT = 2.0
# a YoY magnitude beyond this is almost always a ratio-base artifact, surfaced as an analytics
# defect (requirement #5) rather than silently narrated.
INCOHERENT_PCT = 100.0


def normalize(metric: str) -> str:
    return re.sub(r"[\s_]+", " ", (metric or "").strip().lower())


def direction_of(yoy: float | None, band: float = STABLE_BAND_PCT) -> str:
    if yoy is None:
        return UNKNOWN
    if yoy > band:
        return UP
    if yoy < -band:
        return DOWN
    return STABLE


@dataclass
class CanonicalFact:
    metric: str
    value: float | None = None
    yoy: float | None = None              # signed YoY % — the ONE headline change
    direction: str = UNKNOWN              # up | down | stable | unknown
    magnitude_pct: float | None = None    # == yoy; the field narrative engines consume
    confidence: float | None = None
    value_format: str = "number"
    forecast_growth: float | None = None
    analytics_warning: str | None = None  # surfaced, never suppressed (requirement #5)
    source: str = "figure_registry"

    def to_dict(self) -> dict:
        return {
            "metric": self.metric, "value": self.value, "yoy": self.yoy,
            "direction": self.direction, "magnitudePct": self.magnitude_pct,
            "confidence": self.confidence, "valueFormat": self.value_format,
            "forecastGrowth": self.forecast_growth, "analyticsWarning": self.analytics_warning,
            "source": self.source,
        }


@dataclass
class CanonicalFactStore:
    facts: dict[str, CanonicalFact] = field(default_factory=dict)   # keyed by exact metric name

    def get(self, metric: str | None) -> CanonicalFact | None:
        if not metric:
            return None
        f = self.facts.get(metric)
        if f is not None:
            return f
        n = normalize(metric)                       # tolerant lookup (Revenue vs revenue)
        return next((v for k, v in self.facts.items() if normalize(k) == n), None)

    def direction(self, metric: str | None) -> str:
        f = self.get(metric)
        return f.direction if f else UNKNOWN

    def metrics(self) -> list[str]:
        return list(self.facts.keys())

    def warnings(self) -> list[CanonicalFact]:
        return [f for f in self.facts.values() if f.analytics_warning]

    def __len__(self) -> int:
        return len(self.facts)

    def to_dict(self) -> dict:
        return {m: f.to_dict() for m, f in self.facts.items()}
