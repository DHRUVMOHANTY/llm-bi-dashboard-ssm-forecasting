"""
Phase 37.5 — Evidence Graph & Traceability.

Makes every recommendation, decision, forecast and confidence score traceable back to the
evidence that produced it, so an executive can answer "why does the platform believe this?"
without reading code. Pure traceability — it consumes existing structured intelligence and
links it; no new analytics, no new findings, no new recommendations.

  models          — EvidenceNode, EvidenceEdge, EvidenceChain, EvidenceGraph
  builder         — build_evidence_graph() from the DecisionPackage + root cause + bundle
  scoring         — TraceabilityScore (0–100)
  explainer       — explain_decision() challenge mode + confidence traceability
  surface_adapter — dashboard evidence count / memo evidence section / decision evidence slide
"""
from __future__ import annotations

from .models import (
    EvidenceNode, EvidenceEdge, EvidenceChain, EvidenceGraph,
)
from .builder import build_evidence_graph
from .scoring import TraceabilityScore, score_traceability
from .explainer import explain_decision, confidence_traceability, evidence_items
from .surface_adapter import (
    evidence_graph_block, inject_dashboard, inject_memo, inject_presentation,
)

__all__ = [
    "EvidenceNode", "EvidenceEdge", "EvidenceChain", "EvidenceGraph",
    "build_evidence_graph", "TraceabilityScore", "score_traceability",
    "explain_decision", "confidence_traceability", "evidence_items",
    "evidence_graph_block", "inject_dashboard", "inject_memo", "inject_presentation",
]
