"""
Phase 39 — Execution Intelligence & Action Planning · models.

Converts a strategic decision into an executable plan: action items, a first-90-days roadmap,
ownership, leading/lagging success metrics, a review cadence and an execution-health status.

This is a PLANNING translation layer over the DecisionPackage / OutcomeModel / EvidenceGraph —
no new forecasting and no new recommendation. Honesty is structural (39.12): unclear ownership
defaults to Leadership (never a fabricated department), an unidentifiable KPI is named as such
("No reliable KPI identified"), and weak evidence yields a VALIDATE-first plan rather than an
investment plan. At build time nothing has executed yet, so execution health is honestly
"unknown" — it is not asserted as on-track.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# 39.5 owner types — a fixed, honest set. Unclear → LEADERSHIP (never an invented department).
LEADERSHIP = "Leadership"
SALES = "Sales"
MARKETING = "Marketing"
OPERATIONS = "Operations"
PRODUCT = "Product"
STRATEGY = "Strategy"
FINANCE = "Finance"
OWNER_TYPES = (LEADERSHIP, SALES, MARKETING, OPERATIONS, PRODUCT, STRATEGY, FINANCE)

# 39.8 execution health states
ON_TRACK = "on_track"
AT_RISK = "at_risk"
BLOCKED = "blocked"
UNKNOWN = "unknown"


@dataclass
class ActionItem:
    """39.3 — one executable action, linked back to the evidence that motivates it."""
    title: str
    description: str
    priority: str                        # high | medium | low
    rationale: str
    owner: str = LEADERSHIP
    phase: str = "0–30"                  # which 90-day window it starts in
    linked_evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"title": self.title, "description": self.description, "priority": self.priority,
                "rationale": self.rationale, "owner": self.owner, "phase": self.phase,
                "linkedEvidence": self.linked_evidence}


@dataclass
class Milestone:
    """39.4 — one window of the first-90-days roadmap."""
    window: str                          # "Days 0–30"
    focus: str
    actions: list[str] = field(default_factory=list)
    exit_criteria: str = ""

    def to_dict(self) -> dict:
        return {"window": self.window, "focus": self.focus, "actions": self.actions,
                "exitCriteria": self.exit_criteria}


@dataclass
class SuccessMetrics:
    """39.6 — leading + lagging indicators (or the honest 'none identified')."""
    leading: list[str] = field(default_factory=list)
    lagging: list[str] = field(default_factory=list)
    note: str = ""                       # "No reliable KPI identified." when none can be named

    def to_dict(self) -> dict:
        return {"leading": self.leading, "lagging": self.lagging, "note": self.note}


@dataclass
class ReviewCheckpoint:
    """39.7 — a scheduled leadership review."""
    at: str                              # "30-day" | "90-day" | "180-day"
    focus: str
    questions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"at": self.at, "focus": self.focus, "questions": self.questions}


@dataclass
class ExecutionHealth:
    """39.8 — execution status. Honest default 'unknown' (nothing has executed yet)."""
    status: str = UNKNOWN                # on_track | at_risk | blocked | unknown
    note: str = ("Execution has not started — status will update from the first review as "
                 "milestones report progress.")

    def to_dict(self) -> dict:
        return {"status": self.status, "note": self.note}


@dataclass
class ExecutionPlan:
    """39.2 — the full executable plan for one decision."""
    decision: str
    objective: str
    owner_type: str
    time_horizon: str
    actions: list[ActionItem] = field(default_factory=list)
    milestones: list[Milestone] = field(default_factory=list)
    success_metrics: SuccessMetrics = field(default_factory=SuccessMetrics)
    review_schedule: list[ReviewCheckpoint] = field(default_factory=list)
    health: ExecutionHealth = field(default_factory=ExecutionHealth)
    validation_first: bool = False       # 39.12 — weak evidence → validate before investing
    sufficient: bool = True

    def next_step(self) -> str:
        return self.actions[0].title if self.actions else "Define the first action with leadership."

    def card(self) -> dict:
        """39.9 — the Action Plan dashboard card."""
        first_review = self.review_schedule[0].at if self.review_schedule else "30-day"
        return {"recommendedAction": self.decision, "nextStep": self.next_step(),
                "owner": self.owner_type, "review": first_review,
                "validationFirst": self.validation_first, "sufficient": self.sufficient}

    def to_dict(self) -> dict:
        return {
            "decision": self.decision, "objective": self.objective,
            "ownerType": self.owner_type, "timeHorizon": self.time_horizon,
            "actions": [a.to_dict() for a in self.actions],
            "milestones": [m.to_dict() for m in self.milestones],
            "successMetrics": self.success_metrics.to_dict(),
            "reviewSchedule": [r.to_dict() for r in self.review_schedule],
            "health": self.health.to_dict(),
            "validationFirst": self.validation_first, "sufficient": self.sufficient,
            "card": self.card(),
        }
