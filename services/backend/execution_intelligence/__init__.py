"""
Phase 39 — Execution Intelligence & Action Planning.

Converts a strategic decision into an executable plan: action items linked to evidence, a
first-90-days roadmap, ownership, leading/lagging success metrics, a review cadence and an
execution-health status. A planning translation layer over the DecisionPackage / OutcomeModel /
EvidenceGraph — no new forecasting, no new recommendation.

Honest by construction (39.12): unclear ownership → Leadership (never a fabricated department),
no nameable KPI → "No reliable KPI identified", weak evidence → a validate-first plan.

  models          — ExecutionPlan, ActionItem, Milestone, SuccessMetrics, ReviewCheckpoint,
                    ExecutionHealth
  planner         — build_execution_plan() + action generation
  milestones      — first-90-days roadmap
  ownership       — owner assignment (fixed owner types, Leadership default)
  monitoring      — success metrics, review cadence, execution health
  surface_adapter — dashboard action card / memo execution section / execution roadmap slide
"""
from __future__ import annotations

from .models import (
    ExecutionPlan, ActionItem, Milestone, SuccessMetrics, ReviewCheckpoint, ExecutionHealth,
    OWNER_TYPES,
)
from .planner import build_execution_plan
from .ownership import owner_for
from .milestones import first_90_days
from .monitoring import success_metrics, review_schedule, initial_health
from .surface_adapter import (
    execution_plan_block, inject_dashboard, inject_memo, inject_presentation,
)

__all__ = [
    "ExecutionPlan", "ActionItem", "Milestone", "SuccessMetrics", "ReviewCheckpoint",
    "ExecutionHealth", "OWNER_TYPES",
    "build_execution_plan", "owner_for", "first_90_days",
    "success_metrics", "review_schedule", "initial_health",
    "execution_plan_block", "inject_dashboard", "inject_memo", "inject_presentation",
]
