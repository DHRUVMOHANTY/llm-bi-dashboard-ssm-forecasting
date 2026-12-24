"""
Semantic time intelligence contracts (Phase 22, slice 6).

A :class:`SemanticTimeComparison` is the reusable, connector-agnostic answer to "how is
this metric trending?" — current vs a comparable prior window, the delta, and the period
it represents (MoM / QoQ / YoY / MTD / QTD / YTD / previous period). It becomes the single
source of truth for KPI deltas, narrative phrasing ("Revenue grew 10.5% YoY"), the
stat-climax, forecasting context, and the studio.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class TimePeriod(str, Enum):
    PREVIOUS_PERIOD = "previous_period"
    MOM = "mom"          # month over month
    QOQ = "qoq"          # quarter over quarter
    YOY = "yoy"          # trailing-twelve-months vs prior twelve (robust to partial years)
    MTD = "mtd"          # month to date vs same window prior year
    QTD = "qtd"          # quarter to date vs same window prior year
    YTD = "ytd"          # year to date vs same window prior year


_PERIOD_LABEL = {
    TimePeriod.PREVIOUS_PERIOD: "vs previous period",
    TimePeriod.MOM: "MoM",
    TimePeriod.QOQ: "QoQ",
    TimePeriod.YOY: "YoY",
    TimePeriod.MTD: "MTD",
    TimePeriod.QTD: "QTD",
    TimePeriod.YTD: "YTD",
}


class SemanticTimeComparison(BaseModel):
    """current vs comparable prior — the reusable semantic time object."""
    metric: str
    period: TimePeriod
    time_dimension: str
    current: float
    previous: float
    delta: float
    delta_pct: float | None = None          # None when the prior is zero
    current_label: str = ""
    previous_label: str = ""
    direction: str = "flat"                 # up | down | flat
    acceleration: str | None = None         # accelerating | decelerating | steady
    label: str = ""                         # human-readable period ("YoY")

    @property
    def period_label(self) -> str:
        return _PERIOD_LABEL.get(self.period, self.period.value)

    def phrase(self) -> str:
        """Narrative-ready: 'Revenue increased 10.5% YoY'."""
        if self.delta_pct is None:
            return f"{self.metric} is flat {self.period_label}"
        verb = "increased" if self.delta_pct > 0 else ("decreased" if self.delta_pct < 0 else "held flat")
        return f"{self.metric} {verb} {abs(self.delta_pct):.1f}% {self.period_label}"
