"""
Phase 34.5.6 / 34.5.7 — Enforcement loop + hard block.

Ties the pieces into the target flow:

    harvest → resolve → rewrite surfaces → RE-harvest → report

so a contradiction is RESOLVED before it reaches the user, not merely detected. Hard block
is resolve-THEN-block: a package only fails if a critical contradiction SURVIVES rewriting.
That makes enabling the block safe — the known resolvable conflicts (the +22.5 vs -3.7 YoY)
are gone by the time the block is evaluated.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .consistency import TrustReport, build_trust_report
from .harvest import harvest_package
from .resolution import Resolution, resolve
from .rewrite import rewrite_surface


@dataclass
class ConsistencyFailureReport:
    """Returned/raised instead of an inconsistent package (spec 34.5.6)."""
    blocked: bool
    reason: str
    surface_consistency_score: int
    critical_contradictions: int
    trust_report: dict = field(default_factory=dict)
    changes: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "blocked": self.blocked,
            "reason": self.reason,
            "surface_consistency_score": self.surface_consistency_score,
            "critical_contradictions": self.critical_contradictions,
            "trust_report": self.trust_report,
            "changes": self.changes,
        }


class ConsistencyError(Exception):
    """Raised by enforce_or_raise when a critical contradiction survives resolution."""
    def __init__(self, report: ConsistencyFailureReport):
        self.report = report
        super().__init__(report.reason)


@dataclass
class EnforcementResult:
    report: TrustReport
    resolution: Resolution
    changes: dict
    failure: ConsistencyFailureReport | None

    @property
    def blocked(self) -> bool:
        return self.failure is not None


def enforce_package(*, dashboard: dict | None = None, presentation: dict | None = None,
                    memo: dict | None = None, hard_block: bool = True,
                    score_floor: int = 90) -> EnforcementResult:
    """Run the full resolve→rewrite→re-harvest loop. Mutates the passed schemas IN PLACE.

    Returns an EnforcementResult whose `report` reflects the package AFTER rewriting.
    `failure` is set when hard_block is on and a critical contradiction (or sub-floor score)
    survives — the caller decides whether to raise or degrade."""
    # 1. harvest what the surfaces currently render
    reg = harvest_package(dashboard=dashboard, presentation=presentation, memo=memo)
    # 2. resolve one canonical fact per (metric, context)
    res = resolve(reg)
    # 3. rewrite each surface in place to agree with the canonical resolution
    changes: dict[str, list[str]] = {}
    for name, sch in (("dashboard", dashboard), ("presentation", presentation), ("memo", memo)):
        if sch is not None:
            _, ch = rewrite_surface(sch, res)
            if ch:
                changes[name] = ch
    # 4. RE-harvest the rewritten surfaces and 5. re-score
    reg2 = harvest_package(dashboard=dashboard, presentation=presentation, memo=memo)
    report = build_trust_report(reg2, suppressed_metrics=res.suppressed_metrics)

    failure: ConsistencyFailureReport | None = None
    if hard_block and (report.critical_contradictions > 0
                       or report.surface_consistency_score < score_floor):
        reason = (f"{report.critical_contradictions} critical contradiction(s) survived "
                  f"resolution; consistency score {report.surface_consistency_score}/100 "
                  f"(floor {score_floor}).")
        failure = ConsistencyFailureReport(
            blocked=True, reason=reason,
            surface_consistency_score=report.surface_consistency_score,
            critical_contradictions=report.critical_contradictions,
            trust_report=report.to_dict(), changes=changes)
    return EnforcementResult(report=report, resolution=res, changes=changes, failure=failure)


def enforce_or_raise(**kwargs) -> EnforcementResult:
    """Like enforce_package but RAISES ConsistencyError when a critical conflict survives
    (the strict spec-34.5.6 behaviour). Surfaces are still rewritten before the raise."""
    result = enforce_package(**kwargs)
    if result.failure is not None:
        raise ConsistencyError(result.failure)
    return result
