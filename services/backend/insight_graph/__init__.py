"""
Phase 31 — Executive Narrative Intelligence (the InsightGraph).

A pure interpretation layer over the AnalyticsBundle that turns figures/drivers/risks/forecasts
into business reasoning: BusinessSignals (S1), RelationshipObservations (S2), Opportunities (S3),
the unifying InsightGraph (S4), a meaning-first executive narrative (S5), and a depth audit (S8).
No new analytics engines — better communication only. Every surface consumes the one graph.
"""
from .audit import classify_depth
from .engine import build_insight_graph
from .memo_prose import compose_memo
from .slide_intel import enrich_slides, presentation_quality_audit, prune_slides
from .models import (
    BusinessSignal,
    DepthAudit,
    ExecutiveNarrative,
    InsightGraph,
    Opportunity,
    RelationshipObservation,
)

__all__ = [
    "InsightGraph", "BusinessSignal", "RelationshipObservation", "Opportunity",
    "ExecutiveNarrative", "DepthAudit", "build_insight_graph", "classify_depth", "compose_memo",
    "enrich_slides", "presentation_quality_audit", "prune_slides",
]
