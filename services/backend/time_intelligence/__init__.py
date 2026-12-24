"""
Time intelligence (Phase 22, slice 6).

``compute_time_intelligence(config, measure)`` returns reusable SemanticTimeComparison
objects (MoM/QoQ/YoY/MTD/QTD/YTD/previous); ``best_time_signal`` picks the headline one.
Deltas are computed in Python over the runtime's bucketed series → identical across every
connector. Supports role-playing dates via the ``time_dim`` argument.
"""

from .engine import best_time_signal, compute_time_intelligence
from .models import SemanticTimeComparison, TimePeriod

__all__ = [
    "compute_time_intelligence",
    "best_time_signal",
    "SemanticTimeComparison",
    "TimePeriod",
]
