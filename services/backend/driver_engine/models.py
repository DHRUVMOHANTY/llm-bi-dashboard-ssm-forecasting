"""
Phase 29B.1 — Driver model.

A Driver answers "WHY did this metric change?" — a causal contributor to CHANGE, not a
share of total. "Western Europe is 31% of Revenue" is a contributor; "Western Europe
generated 62% of Revenue growth YoY" is a driver. Only the latter is represented here.
"""
from __future__ import annotations

from pydantic import BaseModel


class Driver(BaseModel):
    """One causal contributor to a metric's change over a period."""
    metric: str
    driver_type: str                         # growth | decline | concentration | mix | volume | rate
    dimension: str | None = None             # the dimension decomposed (None for volume/rate)
    dimension_value: str | None = None       # the contributing value (None for volume/rate)
    contribution_to_change: float | None = None   # absolute Δ attributed to this driver
    contribution_pct: float | None = None         # % of the metric's total Δ
    direction: str = "neutral"               # positive | negative
    explanation: str = ""                    # evidence-backed sentence
    confidence: float = 0.5                  # 0–1
    period: str = "YoY"                       # the comparison window
