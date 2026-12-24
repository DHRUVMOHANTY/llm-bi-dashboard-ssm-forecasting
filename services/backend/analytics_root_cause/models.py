"""
Phase 71 — Failure Attribution & Root Cause Analysis Engine: data contracts.

Plain, serialisable dataclasses, matching the style of ``analytics_evaluation.models``. This
package consumes Phase 70's already-computed ``ParsedDashboard``/``DashboardScore``/``Finding``
objects (never re-scores a dashboard itself) and adds ONE new layer: WHY each finding happened —
the responsible module, the responsible deterministic rule, and a concrete repair. No LLM, no new
scoring — every attribution is either a static, architecturally-grounded fact (this whole session
built or fixed every module named here) or a number read directly off the dashboard's own schema.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Attribution:
    """WHY one Finding happened — Step 2's four required fields, plus a repair (Step 9)."""
    code: str
    dashboard_id: str
    root_cause: str
    module: str
    rule: str
    repair: str
    detail: str = ""     # instance-specific evidence (e.g. actual importance scores when resolvable)

    def to_dict(self) -> dict:
        return {"code": self.code, "dashboardId": self.dashboard_id, "rootCause": self.root_cause,
                "module": self.module, "rule": self.rule, "repair": self.repair, "detail": self.detail}


@dataclass(frozen=True)
class DecisionStep:
    """One node in a reconstructed decision trace (Step 1)."""
    stage: str            # "candidate_kpis" | "ranking_scores" | "objective_match" | "final_selection" | ...
    description: str
    value: str = ""


@dataclass(frozen=True)
class DecisionTrace:
    """The full reconstructed trace for one dashboard's headline (or another traced decision)."""
    dashboard_id: str
    subject: str           # "headline" | "recommendation:<title>" | ...
    steps: tuple[DecisionStep, ...] = ()
    live_verified: bool = False   # True when at least one step used a live Knowledge Pack lookup

    def to_dict(self) -> dict:
        return {"dashboardId": self.dashboard_id, "subject": self.subject, "liveVerified": self.live_verified,
                "steps": [{"stage": s.stage, "description": s.description, "value": s.value} for s in self.steps]}


@dataclass(frozen=True)
class CascadeChain:
    """Step 7 — one upstream failure's downstream ripple within a single dashboard."""
    dashboard_id: str
    chain: tuple[str, ...]     # ordered failure codes, upstream first
    depth: int

    def to_dict(self) -> dict:
        return {"dashboardId": self.dashboard_id, "chain": list(self.chain), "depth": self.depth}


@dataclass(frozen=True)
class ConfidenceDeduction:
    factor: str
    deduction: float
    reason: str


@dataclass(frozen=True)
class ConfidenceBreakdown:
    """Step 8 — confidence explained as a starting point minus named deductions, not a bare number."""
    dashboard_id: str
    final_score: float
    deductions: tuple[ConfidenceDeduction, ...] = ()

    def to_dict(self) -> dict:
        return {"dashboardId": self.dashboard_id, "finalScore": round(self.final_score, 1),
                "deductions": [{"factor": d.factor, "deduction": round(d.deduction, 1), "reason": d.reason}
                               for d in self.deductions]}


@dataclass
class ModuleImpact:
    module: str
    failure_count: int
    dashboard_ids: set[str] = field(default_factory=set)
    codes: set[str] = field(default_factory=set)

    def to_dict(self) -> dict:
        return {"module": self.module, "failureCount": self.failure_count,
                "dashboardCount": len(self.dashboard_ids), "codes": sorted(self.codes)}


@dataclass
class RuleImpact:
    rule: str
    module: str
    failure_count: int
    dashboard_ids: set[str] = field(default_factory=set)

    def to_dict(self) -> dict:
        return {"rule": self.rule, "module": self.module, "failureCount": self.failure_count,
                "dashboardCount": len(self.dashboard_ids)}


@dataclass
class RepairAction:
    repair: str
    module: str
    codes: set[str] = field(default_factory=set)
    dashboard_ids: set[str] = field(default_factory=set)

    def to_dict(self) -> dict:
        return {"repair": self.repair, "module": self.module, "codes": sorted(self.codes),
                "dashboardsFixed": len(self.dashboard_ids)}
