"""
Metric intelligence (Phase 22, slice 2).

``build_metric_ranking(model, catalog)`` ranks a model's measures into semantic roles,
importance tiers, and per-fact headline/secondary/supporting splits — the single source
of truth dashboards, presentations, and narrative weighting consume to decide what matters.
"""

from .engine import build_metric_ranking
from .models import (
    FactMetrics,
    MetricProfile,
    MetricRanking,
    MetricRole,
)

__all__ = [
    "build_metric_ranking",
    "MetricRanking",
    "MetricProfile",
    "FactMetrics",
    "MetricRole",
]
