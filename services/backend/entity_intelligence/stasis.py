"""
Phase 35.7 — Strategic Stasis Detector.

The platform over-indexes on movement; it will narrate a -3.7% wiggle as a crisis. The
more important strategic truth for a business like Chinook (449→481→470→478→451 over five
years) is *stasis*: stable but with no durable growth engine. That is a top-tier finding,
not a footnote.

Pure function over a value series.
"""
from __future__ import annotations

import statistics

from .models import GrowthStasisFinding

_MAX_CV_FOR_STASIS = 0.15        # low relative variability
_MAX_NET_GROWTH = 12.0          # |first→last| under this % over the whole window
_MIN_PERIODS = 5                # need enough history to claim "no growth engine"


def detect_stasis(series: list[float], *, min_periods: int = _MIN_PERIODS,
                  unit: str = "Revenue") -> GrowthStasisFinding | None:
    """Detect a long, low-variance, net-flat series. Returns None if not enough history."""
    vals = [float(v) for v in series if v is not None]
    if len(vals) < min_periods:
        return None
    mean = statistics.fmean(vals)
    if abs(mean) < 1e-9:
        return None
    std = statistics.pstdev(vals)
    cv = std / abs(mean)
    net_growth = (vals[-1] - vals[0]) / abs(vals[0]) * 100.0 if vals[0] else 0.0

    is_stasis = cv <= _MAX_CV_FOR_STASIS and abs(net_growth) <= _MAX_NET_GROWTH
    if is_stasis:
        headline = (f"{unit} has been effectively flat for {len(vals)} periods "
                    f"(mean {mean:,.0f}, ±{cv:.0%}, net {net_growth:+.1f}% start-to-finish). "
                    f"The business is stable but has not established a durable growth engine.")
        conf = min(0.9, 0.6 + (0.15 - cv))
    else:
        headline = ""
        conf = 0.0
    return GrowthStasisFinding(periods=len(vals), mean=mean, cv=cv, net_growth_pct=net_growth,
                               is_stasis=is_stasis, headline=headline, confidence=conf)
