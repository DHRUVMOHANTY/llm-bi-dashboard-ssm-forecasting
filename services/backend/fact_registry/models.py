"""
Phase 34.1 — Canonical Fact.

A `Fact` is the single unit of truth for one number, in one context, for one metric.
Every surface (dashboard, presentation, memo, forecast, decision) registers the numbers
it renders here; nothing downstream may invent or recompute a metric fact.

DESIGN NOTE (honest): this layer does NOT introduce a new context taxonomy. It reuses
``trust_layer.metric_context_registry.MetricContext`` so the whole platform has exactly
ONE definition of "what kind of number is this". The Fact adds the governance fields the
spec requires (unit, timeframe, comparison_base, confidence, source) on top of that
taxonomy — it is a wrapper, not a competitor, to the existing registries.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from trust_layer.metric_context_registry import MetricContext

# ── comparison_base vocabulary (how `value` relates to a baseline) ──────────────────
ABSOLUTE = "absolute"        # a level: $2,328 current revenue
YOY = "YoY"                  # vs the same period one year earlier
QOQ = "QoQ"
MOM = "MoM"
FORECAST = "forecast"        # projected level / change at a horizon
SHARE = "share"             # a segment's fraction of a total
CONTRIBUTION = "contribution"  # a driver's fraction of a *change*

# Which MetricContexts represent a % change over time (a real growth/decline signal)…
_CHANGE_CONTEXTS = frozenset({
    MetricContext.YOY, MetricContext.QOQ, MetricContext.MOM, MetricContext.FORECAST_DELTA,
})
# …and which are a fraction of a total (must NEVER be read as growth).
_SHARE_CONTEXTS = frozenset({MetricContext.SEGMENT_SHARE, MetricContext.CONTRIBUTION})


@dataclass(frozen=True)
class Fact:
    """One canonical number. Immutable so a surface can never mutate a shared truth."""
    metric: str
    value: float
    unit: str                       # "USD" | "%" | "count" | "ratio" | …
    timeframe: str                  # "FY2025" | "FY2024→FY2025" | "next_12_months" | …
    comparison_base: str            # ABSOLUTE | YOY | FORECAST | SHARE | …
    grain: str                      # "annual" | "monthly" | "quarterly" | "total"
    context: MetricContext          # the canonical taxonomy (one definition platform-wide)
    confidence: float = 1.0         # 0–1
    source: str = ""                # producing surface/engine: "dashboard" | "memo" | …

    # ── identity ────────────────────────────────────────────────────────────────
    @property
    def key(self) -> tuple[str, MetricContext]:
        """Canonical identity: a metric has exactly ONE fact per context.
        (Revenue, YOY) is one truth; (Revenue, FORECAST_DELTA) is a different truth."""
        return (self.metric.strip().lower(), self.context)

    @property
    def is_change(self) -> bool:
        return self.context in _CHANGE_CONTEXTS

    @property
    def is_share(self) -> bool:
        return self.context in _SHARE_CONTEXTS

    @property
    def signature(self) -> str:
        return (f"{self.metric}|{self.context.value}|{self.comparison_base}|"
                f"{self.grain}|{self.timeframe}")


class FactRegistry:
    """The single source of truth for a package (dashboard + presentation + memo).

    Surfaces `register()` every number they render. The registry keeps every appearance
    (for reuse/consistency auditing) and resolves the ONE canonical fact per (metric,
    context) — the highest-confidence, earliest-registered appearance. Downstream, a
    surface should `canonical(metric, context)` rather than recompute.
    """

    def __init__(self) -> None:
        self._appearances: list[Fact] = []

    # ── registration ────────────────────────────────────────────────────────────
    def register(self, fact: Fact) -> Fact:
        self._appearances.append(fact)
        return fact

    def register_value(self, metric: str, value: float, *, unit: str, timeframe: str,
                       comparison_base: str, grain: str, context: MetricContext,
                       confidence: float = 1.0, source: str = "") -> Fact:
        return self.register(Fact(
            metric=metric, value=value, unit=unit, timeframe=timeframe,
            comparison_base=comparison_base, grain=grain, context=context,
            confidence=confidence, source=source))

    # ── reads ───────────────────────────────────────────────────────────────────
    @property
    def appearances(self) -> list[Fact]:
        return list(self._appearances)

    def by_key(self) -> dict[tuple[str, MetricContext], list[Fact]]:
        out: dict[tuple[str, MetricContext], list[Fact]] = {}
        for f in self._appearances:
            out.setdefault(f.key, []).append(f)
        return out

    def canonical(self, metric: str, context: MetricContext) -> Fact | None:
        """The one true fact for (metric, context): highest confidence wins ties broken
        by registration order (first surface to assert it)."""
        bucket = [f for f in self._appearances if f.key == (metric.strip().lower(), context)]
        if not bucket:
            return None
        return max(bucket, key=lambda f: (f.confidence, -self._appearances.index(f)))

    def canonical_facts(self) -> list[Fact]:
        seen: dict[tuple[str, MetricContext], Fact] = {}
        for key in self.by_key():
            metric_name = next(f.metric for f in self._appearances if f.key == key)
            seen[key] = self.canonical(metric_name, key[1])
        return list(seen.values())

    # ── stats ───────────────────────────────────────────────────────────────────
    @property
    def fact_count(self) -> int:
        """Number of DISTINCT canonical facts (one per metric+context)."""
        return len(self.by_key())

    @property
    def appearance_count(self) -> int:
        return len(self._appearances)

    @property
    def reuse_rate(self) -> float:
        """Fraction of appearances that reuse an existing canonical fact rather than
        introduce a new one. 1.0 = every surface drew from the same truth (the goal)."""
        if not self._appearances:
            return 1.0
        return 1.0 - (self.fact_count / self.appearance_count)
