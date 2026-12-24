"""
Phase 35 — Entity Root Cause Intelligence.

Moves explanations from metric-level ("volume declined") to entity-level ("USA was the
largest market move") — and, where the data doesn't support a cause, says so plainly.

  models       — MemberChange, AttributionResult, EntityCause, RootCauseChain,
                 GrowthStasisFinding, EntityOpportunity, EntityRootCause
  attribution  — pure attribution + the stability/noise guard (anti-fabrication core)
  stasis       — strategic stasis detector (flat-for-N-periods)
  engine       — runtime-backed orchestrator: analyze_root_cause(config, metric)

Interpretation layer only — no analytics engines are modified.
"""
from __future__ import annotations

from .models import (
    MemberChange, AttributionResult, EntityCause, RootCauseChain,
    GrowthStasisFinding, EntityOpportunity, EntityRootCause,
)
from .attribution import attribute
from .stasis import detect_stasis
from .engine import analyze_root_cause
from .surface_adapter import (
    primary_case, root_cause_statements, executive_position, opportunity_statements,
    recommendation_statements, decision_statement, root_cause_slide,
    inject_memo, inject_presentation, scrub_schema, BANNED_SUBSTRINGS,
)
from .legacy_reconcile import reconcile_legacy

__all__ = [
    "MemberChange", "AttributionResult", "EntityCause", "RootCauseChain",
    "GrowthStasisFinding", "EntityOpportunity", "EntityRootCause",
    "attribute", "detect_stasis", "analyze_root_cause",
    # 35.8 / 35.9 surface adapters
    "primary_case", "root_cause_statements", "executive_position",
    "opportunity_statements", "recommendation_statements", "decision_statement",
    "root_cause_slide", "inject_memo", "inject_presentation", "scrub_schema",
    "BANNED_SUBSTRINGS",
    # 39.5 legacy-surface reconciliation
    "reconcile_legacy",
]
