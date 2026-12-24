"""
Phase 33.2 — Metric Context Registry.

Every metric figure must carry an explicit context label before it can be rendered.
This prevents the core contradiction: "Revenue +98%" (concentration share) and
"Revenue -3.7%" (YoY delta) appearing as if they describe the same thing.

The Chinook failure: contribution_pct (98% = None's share of Revenue) was inserted
into a template slot meant for delta_pct (YoY growth rate), producing "Revenue +98%"
in the memo header — a fabricated growth figure.

Context taxonomy:
  CURRENT      — absolute value in current period ("Revenue is $2,328")
  YOY          — year-over-year % change ("-3.7% vs prior year")
  QOQ          — quarter-over-quarter % change
  MOM          — month-over-month % change
  FORECAST     — forward projection value ("$34.48/month projected")
  FORECAST_DELTA — % change from now to forecast horizon ("-11% over 12 months")
  SEGMENT_SHARE  — a segment's % of total ("USA = 22.5% of Revenue")
  CONTRIBUTION   — a driver's % of the *change* ("Volume drove 100% of the change")
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class MetricContext(str, Enum):
    CURRENT = "current"
    YOY = "yoy"
    QOQ = "qoq"
    MOM = "mom"
    FORECAST = "forecast"
    FORECAST_DELTA = "forecast_delta"
    SEGMENT_SHARE = "segment_share"
    CONTRIBUTION = "contribution"


# Contexts that represent % change over time — safe to display as growth/decline signals.
_CHANGE_CONTEXTS: frozenset[MetricContext] = frozenset({
    MetricContext.YOY,
    MetricContext.QOQ,
    MetricContext.MOM,
    MetricContext.FORECAST_DELTA,
})

# Contexts that represent a share/fraction of total — MUST NOT be confused with growth.
_SHARE_CONTEXTS: frozenset[MetricContext] = frozenset({
    MetricContext.SEGMENT_SHARE,
    MetricContext.CONTRIBUTION,
})


@dataclass
class MetricFigure:
    """One labeled metric appearance in a document."""
    metric: str
    value: float
    context: MetricContext
    grain: str = "total"         # "total" | "monthly" | "weekly" | "daily"
    period_label: str = ""       # e.g. "2025", "Jan–Dec 2025", "next 12 months"
    surface: str = ""            # "dashboard" | "memo" | "presentation" | "insight"

    @property
    def display_label(self) -> str:
        """Human-readable context label for rendering."""
        labels = {
            MetricContext.CURRENT: "Current",
            MetricContext.YOY: "vs. Prior Year",
            MetricContext.QOQ: "vs. Prior Quarter",
            MetricContext.MOM: "vs. Prior Month",
            MetricContext.FORECAST: f"Projected ({self.grain})",
            MetricContext.FORECAST_DELTA: "Forecast Change",
            MetricContext.SEGMENT_SHARE: "% of Total",
            MetricContext.CONTRIBUTION: "% of Change",
        }
        return labels.get(self.context, self.context.value)


@dataclass
class ConflictReport:
    """A detected context conflict for the same metric."""
    metric: str
    figure_a: MetricFigure
    figure_b: MetricFigure
    conflict_type: str       # "share_used_as_growth" | "value_mismatch" | "grain_mismatch"
    description: str

    @property
    def severity(self) -> str:
        if self.conflict_type == "share_used_as_growth":
            return "critical"
        if self.conflict_type == "value_mismatch":
            return "high"
        return "medium"


class MetricContextRegistry:
    """
    Register every metric figure with its context before it enters a document.
    Detect conflicts when the same metric appears with incompatible contexts
    or different values for the same context.

    One instance per document (memo, deck, or dashboard).
    """

    def __init__(self) -> None:
        # metric → list of registered figures
        self._figures: dict[str, list[MetricFigure]] = {}
        self._conflicts: list[ConflictReport] = []

    def register(self, metric: str, value: float, context: MetricContext,
                 grain: str = "total", period_label: str = "", surface: str = "") -> MetricFigure:
        """Register one metric appearance. Returns the MetricFigure for chaining."""
        fig = MetricFigure(
            metric=metric, value=value, context=context,
            grain=grain, period_label=period_label, surface=surface,
        )
        bucket = self._figures.setdefault(metric, [])

        # Check for conflicts with existing registrations
        for existing in bucket:
            conflict = self._check_conflict(existing, fig)
            if conflict:
                self._conflicts.append(conflict)

        bucket.append(fig)
        return fig

    def _check_conflict(self, a: MetricFigure, b: MetricFigure) -> ConflictReport | None:
        """Detect and return a conflict between two appearances of the same metric."""
        # Critical: share context used where change context expected (or vice versa)
        if a.context in _SHARE_CONTEXTS and b.context in _CHANGE_CONTEXTS:
            if abs(a.value - b.value) < 1.0:
                # Same numeric value used in both contexts — the bug
                return ConflictReport(
                    metric=a.metric,
                    figure_a=a,
                    figure_b=b,
                    conflict_type="share_used_as_growth",
                    description=(
                        f"'{a.metric}' value {a.value:.1f}% registered as "
                        f"'{a.context.value}' (share) and '{b.context.value}' (change). "
                        f"A segment's share of total is NOT the same as a growth rate. "
                        f"This produces fabricated figures like 'Revenue +98%' when 98% "
                        f"means a segment's concentration, not YoY growth."
                    ),
                )
        if b.context in _SHARE_CONTEXTS and a.context in _CHANGE_CONTEXTS:
            if abs(a.value - b.value) < 1.0:
                return ConflictReport(
                    metric=a.metric,
                    figure_a=b,
                    figure_b=a,
                    conflict_type="share_used_as_growth",
                    description=(
                        f"'{b.metric}' share value {b.value:.1f}% used in a change context."
                    ),
                )

        # High: same context, same grain, significantly different values
        if (a.context == b.context and a.grain == b.grain
                and a.context not in _SHARE_CONTEXTS):
            # Allow small floating-point drift (< 0.5pp)
            if abs(a.value - b.value) > 0.5:
                return ConflictReport(
                    metric=a.metric,
                    figure_a=a,
                    figure_b=b,
                    conflict_type="value_mismatch",
                    description=(
                        f"'{a.metric}' {a.context.value} appears as {a.value:.1f}% "
                        f"in '{a.surface}' and {b.value:.1f}% in '{b.surface}'. "
                        f"All surfaces must use the same canonical value for the same context."
                    ),
                )

        # Medium: same metric, forecast at different grains without labels
        if a.context == MetricContext.FORECAST and b.context == MetricContext.FORECAST:
            if a.grain != b.grain:
                return ConflictReport(
                    metric=a.metric,
                    figure_a=a,
                    figure_b=b,
                    conflict_type="grain_mismatch",
                    description=(
                        f"'{a.metric}' forecast shown at '{a.grain}' grain in '{a.surface}' "
                        f"and '{b.grain}' grain in '{b.surface}' without grain labels. "
                        f"Both must display their grain unit."
                    ),
                )
        return None

    def conflicts(self) -> list[ConflictReport]:
        return list(self._conflicts)

    def has_critical_conflicts(self) -> bool:
        return any(c.severity == "critical" for c in self._conflicts)

    def figures_for(self, metric: str) -> list[MetricFigure]:
        return list(self._figures.get(metric, []))

    def all_metrics(self) -> list[str]:
        return list(self._figures.keys())

    def stats(self) -> dict:
        return {
            "metrics_registered": len(self._figures),
            "total_appearances": sum(len(v) for v in self._figures.values()),
            "conflicts": len(self._conflicts),
            "critical_conflicts": sum(1 for c in self._conflicts if c.severity == "critical"),
        }
