"""
Phase 69, Module 10 — Executive Story Builder.

Pure assembly over material EVERY other module in this package already computed — no new
reasoning is generated here. Answers the six questions the mission names, each sourced from a
named, specific object (never a generic filler sentence):

    what changed?          -> the metric's own observed move (``_common.observed_move``)
    why?                    -> the strongest cross-KPI pattern, or the strongest driver's mechanism
    why does it matter?     -> the Executive Objective this KPI is a primary KPI of (Module 1)
    what if nothing changes?-> the highest-ranked risk-sourced opportunity (Module 7)
    what should leadership do? -> the highest-confidence EBRE recommendation (Module 8)
    expected business outcome? -> that recommendation's expected outcome
"""
from __future__ import annotations

from ._common import observed_move, resolve_concept
from .models import (
    CrossKPIPattern, DriverExplanation, EBRERecommendation, ExecutiveObjective,
    ExecutiveStory, Opportunity,
)


def build_story(metric: str, bundle, adapter, *,
                 primary_objective: ExecutiveObjective | None,
                 cross_kpi_patterns: list[CrossKPIPattern],
                 driver_explanations: list[DriverExplanation],
                 opportunities: list[Opportunity],
                 recommendations: list[EBRERecommendation]) -> ExecutiveStory:
    concept = resolve_concept(metric, adapter)
    name = concept.name if concept is not None else metric
    direction, magnitude = observed_move(metric, bundle, adapter)

    if direction == "flat":
        what_changed = f"{name} has no clear observed move this period."
    elif magnitude is not None:
        what_changed = f"{name} moved {direction} {abs(magnitude):.0f}% this period."
    else:
        what_changed = f"{name} moved {direction} this period."

    if cross_kpi_patterns:
        why = cross_kpi_patterns[0].narrative
    elif driver_explanations and driver_explanations[0].mechanism:
        top = driver_explanations[0]
        why = top.mechanism + (f" Evidence: {', '.join(top.evidence)}." if top.evidence else "")
    else:
        why = f"No authored causal driver resolves for {name} this period; the move is reported without an attributed cause."

    if primary_objective is not None:
        why_it_matters = (f"{name} is a primary KPI for the \"{primary_objective.name}\" "
                           f"executive objective.")
    else:
        why_it_matters = f"{name} is tracked but is not currently authored as a primary KPI of a named executive objective."

    risk_opps = [o for o in opportunities if o.source_type == "risk"]
    if risk_opps:
        if_nothing_changes = risk_opps[0].rationale or risk_opps[0].title
    else:
        if_nothing_changes = "No evidence-backed risk is currently associated with this trend continuing unaddressed."

    if recommendations:
        top_rec = max(recommendations, key=lambda r: r.confidence)
        leadership_action = f"{top_rec.business_lever}: {top_rec.action}"
        expected_outcome = top_rec.expected_outcome
    else:
        leadership_action = "No evidence-backed recommendation is currently available for this metric."
        expected_outcome = ""

    return ExecutiveStory(
        what_changed=what_changed, why=why, why_it_matters=why_it_matters,
        if_nothing_changes=if_nothing_changes, leadership_action=leadership_action,
        expected_outcome=expected_outcome)
