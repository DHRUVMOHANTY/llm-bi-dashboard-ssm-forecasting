"""
Phase 39.2 / 39.3 — execution plan assembly + action generation.

build_execution_plan() turns a DecisionPackage (+ the outcome model + evidence graph) into an
ExecutionPlan. The execution MODE is chosen honestly from the decision's nature:

  validate     a new / unproven move (building a growth engine, a weak or early signal, low
               confidence, or insufficient evidence) → prove it with a pilot BEFORE investing.
  invest       a confident, proven growth driver → mobilise and scale.
  defend       a decline / structural risk → stabilise and intervene.
  investigate  a mixed picture with no single driver → sharpen before committing.

Actions are linked back to the evidence graph (39.3 linked_evidence). No new analytics — the plan
restates and sequences what the decision layers already concluded.
"""
from __future__ import annotations

from .milestones import first_90_days
from .models import (
    ActionItem, ExecutionPlan, LEADERSHIP, OPERATIONS, STRATEGY, SALES,
)
from .monitoring import initial_health, review_schedule, success_metrics
from .ownership import owner_for, plan_owner

_DECLINE = ("controlled_decline", "structural_risk", "turnaround_required")


def build_execution_plan(pkg, *, outcome=None, graph=None, rc=None, domain=None) -> ExecutionPlan:
    metric = getattr(pkg, "metric", None) or getattr(rc, "metric", "Revenue")
    archetype = getattr(pkg, "archetype", "") or ""
    decision = getattr(pkg, "recommended_action", "Act on the identified signal")
    sufficient = getattr(pkg, "sufficient", True)

    entity, opp_weak = _lead_opportunity(pkg)
    conf_low = _confidence_low(pkg)
    outcome_uncertain = bool(getattr(outcome, "uncertain", False))

    mode = _mode(archetype, sufficient, conf_low, opp_weak, outcome_uncertain)
    validation_first = mode == "validate"
    evidence = _evidence_links(pkg, graph)

    actions = _actions(mode=mode, metric=metric, entity=entity, archetype=archetype,
                       decision=decision, evidence=evidence, sufficient=sufficient, domain=domain)
    milestones = first_90_days(actions, mode=mode, entity=entity)
    metrics = success_metrics(metric=metric, archetype=archetype, entity=entity,
                              sufficient=sufficient, domain=domain)
    horizon = _horizon(outcome)
    objective = _objective(decision, outcome, metric)
    owner = plan_owner(decision, archetype, actions)

    return ExecutionPlan(
        decision=decision, objective=objective, owner_type=owner, time_horizon=horizon,
        actions=actions, milestones=milestones, success_metrics=metrics,
        review_schedule=review_schedule(), health=initial_health(),
        validation_first=validation_first, sufficient=sufficient)


# ── mode + objective ────────────────────────────────────────────────────────────────

def _mode(archetype, sufficient, conf_low, opp_weak, outcome_uncertain) -> str:
    if not sufficient:
        return "validate"
    if archetype in _DECLINE:
        return "defend"
    if archetype == "mixed_picture":
        return "investigate"
    if archetype == "strategic_stagnation":
        return "validate"          # building a NEW growth engine is unproven → validate first
    if conf_low or opp_weak or outcome_uncertain:
        return "validate"
    return "invest"


def _objective(decision, outcome, metric) -> str:
    expected = getattr(getattr(outcome, "scenario", None), "expected_outcome", "") if outcome else ""
    if expected:
        return f"{decision} — {expected}"
    return f"{decision} to improve the trajectory of {metric}."


def _horizon(outcome) -> str:
    h = getattr(getattr(outcome, "scenario", None), "time_horizon", "") if outcome else ""
    return h or "6–18 months"


# ── action generation (39.3) ──────────────────────────────────────────────────────

def _actions(*, mode, metric, entity, archetype, decision, evidence, sufficient,
            domain=None) -> list[ActionItem]:
    if not sufficient:
        return [
            ActionItem("Gather more evidence before committing to a strategic action",
                       "Collect more history or a clearer signal before allocating capital.",
                       "high", "Evidence is currently insufficient for a high-confidence "
                       "recommendation.", owner=STRATEGY, phase="0–30", linked_evidence=evidence),
            ActionItem("Re-run the analysis once a clearer signal is available",
                       "Repeat the decision analysis when more data exists.",
                       "medium", "Avoids acting on noise.", owner=LEADERSHIP, phase="30–60"),
        ]

    ent = entity or "the strongest segment"
    if mode == "validate":
        # v1.2 Task 2/7 — found live on an HR dataset: this fell back to "Launch a growth-engine
        # validation experiment" owned by MARKETING regardless of domain (Payroll Cost has
        # nothing to do with acquisition or marketing). Domain-aware phrasing/ownership instead;
        # a named entity still leads (concrete beats generic), but never framed as "acquisition".
        if entity:
            lead = f"Launch a validation experiment focused on {ent}"
            lead_rationale = f"{ent} identified as the strongest emerging opportunity."
        else:
            from executive_narrative.domain_language import stagnation_initiative
            lead = stagnation_initiative(domain, metric)
            lead_rationale = f"No single emerging segment identified — validate {metric.lower()} improvement directly."
        return [
            ActionItem(lead,
                       f"Run a time-boxed, low-cost experiment to test the {ent} growth hypothesis." if entity
                       else f"Run a time-boxed pilot before committing further investment in {metric}.",
                       "high", lead_rationale,
                       owner=owner_for(lead, archetype), phase="0–30", linked_evidence=evidence),
            ActionItem("Run a pilot and instrument leading indicators",
                       "Stand up the pilot and put leading-indicator tracking in place.",
                       "high", "Leading indicators reveal traction before lagging revenue moves.",
                       owner=STRATEGY, phase="30–60", linked_evidence=evidence),
            ActionItem("Define leading and lagging success metrics",
                       "Agree the KPIs the pilot will be judged on.",
                       "medium", "A plan without measurable success criteria cannot be reviewed.",
                       owner=OPERATIONS, phase="0–30"),
            ActionItem("Review pilot results before committing further investment",
                       "Make an evidence-based go / no-go call after the pilot.",
                       "medium", "Investing ahead of evidence risks misallocating capital.",
                       owner=LEADERSHIP, phase="60–90", linked_evidence=evidence),
        ]
    if mode == "defend":
        return [
            ActionItem(f"Confirm and address the driver of the {metric} decline",
                       f"Validate the root cause and act on it.",
                       "high", "Leaving a decline driver unaddressed compounds the erosion.",
                       owner=LEADERSHIP, phase="0–30", linked_evidence=evidence),
            ActionItem("Protect the largest revenue base while intervening",
                       "Shield the core base from further erosion during the intervention.",
                       "high", "The largest base is the most expensive to lose.",
                       owner=SALES, phase="0–30"),
            ActionItem("Instrument churn / attrition leading indicators",
                       "Track the leading signals of further deterioration.",
                       "medium", "Leading indicators give early warning before revenue confirms it.",
                       owner=OPERATIONS, phase="30–60"),
            ActionItem("Re-measure the trajectory and confirm or change course",
                       "Reassess at 90 days against the intervention.",
                       "medium", "The strategy must adapt to whether the decline is arrested.",
                       owner=LEADERSHIP, phase="60–90", linked_evidence=evidence),
        ]
    if mode == "investigate":
        return [
            ActionItem("Isolate the candidate drivers behind the mixed picture",
                       "Separate the offsetting / diffuse movements into testable drivers.",
                       "high", "No single driver currently dominates the data.",
                       owner=STRATEGY, phase="0–30", linked_evidence=evidence),
            ActionItem("Gather the missing evidence before committing capital",
                       "Close the evidence gaps that keep the picture mixed.",
                       "high", "Acting on an inconclusive picture risks misallocation.",
                       owner=STRATEGY, phase="0–30"),
            ActionItem("Act on the clearest driver and define success",
                       "Take a focused action on the strongest available signal.",
                       "medium", "Progress beats paralysis once a driver clears the noise.",
                       owner=LEADERSHIP, phase="30–60", linked_evidence=evidence),
        ]
    # invest
    lead = (f"Scale {ent} as a proven growth channel" if entity
            else "Scale the proven growth driver")
    return [
        ActionItem(lead,
                   f"Increase investment behind {ent}, the proven contributor.",
                   "high", f"{ent} is the strongest, most durable growth driver.",
                   owner=owner_for(decision, archetype) or SALES, phase="0–30",
                   linked_evidence=evidence),
        ActionItem("Stand up the core initiative and track it weekly",
                   "Mobilise the team, confirm budget, and track leading indicators.",
                   "high", "Momentum compounds when executed deliberately.",
                   owner=OPERATIONS, phase="30–60", linked_evidence=evidence),
        ActionItem("Define leading and lagging success metrics",
                   "Agree the KPIs the initiative will be judged on.",
                   "medium", "A plan without measurable success criteria cannot be reviewed.",
                   owner=OPERATIONS, phase="0–30"),
        ActionItem("Review early results and decide to scale or adjust",
                   "Make a scale / adjust decision after the first results.",
                   "medium", "Early evidence should govern how hard to push.",
                   owner=LEADERSHIP, phase="60–90", linked_evidence=evidence),
    ]


# ── helpers ─────────────────────────────────────────────────────────────────────────

def _evidence_links(pkg, graph) -> list[str]:
    if graph is not None:
        try:
            from evidence_graph import evidence_items
            items = evidence_items(graph)
            if items:
                return items[:3]
        except Exception:
            pass
    return list(getattr(pkg, "supporting_evidence", None) or [])[:3]


def _lead_opportunity(pkg):
    opps = getattr(pkg, "opportunities", None) or []
    if not opps:
        return None, False
    top = opps[0]
    weak = float(getattr(top, "confidence", 1.0) or 1.0) < 0.55 \
        or float(getattr(top, "opportunity_score", 10.0) or 10.0) < 4.0
    return getattr(top, "entity", None), weak


def _confidence_low(pkg) -> bool:
    dc = getattr(pkg, "decision_confidence", None)
    return getattr(dc, "label", "") == "Low" if dc is not None else True
