"""
Semantic Metric Registry (Analytics Quality Sprint 1).

Interprets, formats, and validates every KPI according to its semantic meaning — currency,
percentage, ratio, count, index, duration, boolean, score, forecast-only, or unknown — so a
metric's DISPLAYED value matches what it actually means. Additive and read-only over every
other engine it consults (metric_intelligence, business_plausibility's authored KPI ranges,
the Phase 54B Narrative Adapter): it classifies and formats, it never re-ranks, re-forecasts,
or re-reasons. See SEMANTIC_REGISTRY.md for the full design and boundary.
"""

from .classifier import classify_semantic_type
from .integrity import aggregate_integrity, semantic_integrity_score
from .models import (
    IntegrityBreakdown,
    RenderedMetric,
    RenderRule,
    SemanticClassification,
    SemanticMetricEntry,
    SemanticRegistry,
    SemanticType,
    SemanticWarning,
    ValidationRange,
    ValidationState,
)
from .registry import build_semantic_registry, integrity_for, render_metric, render_named_metric
from .rendering import render_display_value, render_rule_for
from .validation import (
    check_format_mismatch,
    check_range,
    check_unit_mismatch,
    expected_range_for,
    validate,
)

__all__ = [
    "SemanticType", "ValidationState",
    "SemanticClassification", "RenderRule", "ValidationRange", "SemanticWarning",
    "RenderedMetric", "IntegrityBreakdown", "SemanticMetricEntry", "SemanticRegistry",
    "classify_semantic_type",
    "render_rule_for", "render_display_value",
    "expected_range_for", "validate", "check_unit_mismatch", "check_format_mismatch", "check_range",
    "semantic_integrity_score", "aggregate_integrity",
    "build_semantic_registry", "render_metric", "render_named_metric", "integrity_for",
]
