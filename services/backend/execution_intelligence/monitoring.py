"""
Phase 39.6 / 39.7 / 39.8 — success metrics, review cadence, execution health.

Success metrics name the leading and lagging indicators from the metric + archetype the decision
is about — never an invented KPI. When none can be honestly named (insufficient evidence) it says
so (39.12: "No reliable KPI identified."). The review cadence is the standard 30 / 90 / 180-day
leadership checkpoints with the three governing questions. Execution health is "unknown" at build
time — nothing has executed yet, so it is not claimed to be on-track.
"""
from __future__ import annotations

from .models import ExecutionHealth, ReviewCheckpoint, SuccessMetrics, UNKNOWN

_NO_KPI = "No reliable KPI identified — validate the signal before setting targets."

# v1.2 Task 2/7 — found live on an HR dataset: the strategic_stagnation leading indicator was
# hardcoded to "New customer acquisition" for EVERY domain (nonsensical for Payroll Cost, OEE,
# OTIF, …). Domain-appropriate leading indicator instead, same domain keys as
# executive_narrative.domain_language.
_STAGNATION_LEADING: dict[str, str] = {
    "hr": "New hires / vacancy fill rate",
    "finance": "New revenue or margin initiatives launched",
    "marketing": "New customer acquisition",
    "supply_chain": "Inventory turnover improvement initiatives",
    "logistics": "On-time delivery improvement initiatives",
    "manufacturing": "Process / yield improvement initiatives launched",
    "crm": "New customer acquisition",
    "saas": "New customer acquisition",
    "retail": "New customer acquisition",
}


def _stagnation_leading(domain: str | None) -> str:
    return _STAGNATION_LEADING.get(domain or "", "New initiative activity")


def success_metrics(*, metric: str, archetype: str, entity: str | None,
                    sufficient: bool, domain: str | None = None) -> SuccessMetrics:
    if not sufficient:
        return SuccessMetrics(note=_NO_KPI)

    m = metric or "the headline metric"
    if archetype == "strategic_stagnation":
        leading = [_stagnation_leading(domain)]
        if entity:
            leading.append(f"Qualified pipeline in {entity}")
        return SuccessMetrics(leading=leading, lagging=[f"{m} growth"])
    if archetype in ("growth_concentration", "growth_acceleration"):
        return SuccessMetrics(
            leading=["New segment / channel contribution", "Revenue share outside the lead driver"],
            lagging=[f"{m} growth", "Concentration ratio"])
    if archetype in ("controlled_decline", "structural_risk", "turnaround_required"):
        return SuccessMetrics(
            leading=["Churn / attrition rate", "Stabilisation of the leading indicator"],
            lagging=[f"{m} trajectory"])
    # mixed / default — we can still name the lagging metric, but the leading one is uncertain
    return SuccessMetrics(
        leading=["Signal clarity (is a dominant driver emerging?)"],
        lagging=[f"{m} movement"],
        note="Leading indicator is provisional until the picture sharpens.")


def review_schedule() -> list[ReviewCheckpoint]:
    q_exec = "Is execution actually happening?"
    q_out = "Is the expected outcome starting to appear?"
    q_strat = "Should the strategy change based on what we've learned?"
    return [
        ReviewCheckpoint(at="30-day", focus="Execution check",
                         questions=[q_exec, "Are the milestones on schedule?"]),
        ReviewCheckpoint(at="90-day", focus="Early outcome check",
                         questions=[q_exec, q_out]),
        ReviewCheckpoint(at="180-day", focus="Strategy review",
                         questions=[q_out, q_strat]),
    ]


def initial_health() -> ExecutionHealth:
    return ExecutionHealth(status=UNKNOWN)
