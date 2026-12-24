"""
Phase 34 — Canonical Fact Registry & Cross-Surface Consistency.

One metric. One source of truth. One interpretation per context.

This package is a GOVERNANCE layer, not a new analytics engine. It reuses the existing
``trust_layer.metric_context_registry.MetricContext`` taxonomy (one definition of "what
kind of number is this" platform-wide), harvests the numbers every surface already
rendered, detects the ways the same metric can disagree with itself, scores cross-surface
consistency, and BLOCKS packages whose surfaces contradict each other.

  models       — Fact (the unit of truth), FactRegistry (one per package)
  labeling     — context-aware rendering (never an unlabeled %, never an unlabeled forecast)
  consistency  — Contradiction Detector V2 + executive TrustReport (0–100 score)
  harvest      — populate a registry from dashboard/presentation/memo schemas
"""
from __future__ import annotations

from trust_layer.metric_context_registry import MetricContext

from .models import (
    Fact, FactRegistry,
    ABSOLUTE, YOY, QOQ, MOM, FORECAST, SHARE, CONTRIBUTION,
)
from .labeling import context_label, format_value, render
from .consistency import (
    Contradiction, TrustReport, detect_contradictions, build_trust_report,
)
from .harvest import (
    harvest_package, harvest_dashboard, harvest_metric_list, harvest_text,
)
from .resolution import Resolution, resolve, select_canonical
from .rewrite import rewrite_surface, rewrite_package
from .enforce import (
    enforce_package, enforce_or_raise, EnforcementResult,
    ConsistencyFailureReport, ConsistencyError,
)

__all__ = [
    "MetricContext",
    "Fact", "FactRegistry",
    "ABSOLUTE", "YOY", "QOQ", "MOM", "FORECAST", "SHARE", "CONTRIBUTION",
    "context_label", "format_value", "render",
    "Contradiction", "TrustReport", "detect_contradictions", "build_trust_report",
    "harvest_package", "harvest_dashboard", "harvest_metric_list", "harvest_text",
    # 34.5 enforcement
    "Resolution", "resolve", "select_canonical",
    "rewrite_surface", "rewrite_package",
    "enforce_package", "enforce_or_raise", "EnforcementResult",
    "ConsistencyFailureReport", "ConsistencyError",
]
