"""
Phase 39.9 / 39.10 / 39.11 — execution plan → surfaces.

  • dashboard  — an Action Plan card (recommended action → next step, owner, review) + the plan
                 on the leadership decision card;
  • memo       — an "Execution Plan" section (what happens next · who owns it · how success is
                 measured · when leadership reviews);
  • deck       — an "Execution Roadmap" slide AFTER Outcome Scenarios, BEFORE Key Takeaways.

Plus the canonical `executionPlan` block on every surface. Honest: an insufficient decision yields
a validate-first / gather-evidence plan, never a fabricated initiative.
"""
from __future__ import annotations

from .models import ExecutionPlan


def execution_plan_block(plan: ExecutionPlan) -> dict:
    return plan.to_dict()


def _augment_card(card: dict, plan: ExecutionPlan) -> None:
    if not isinstance(card, dict):
        return
    card["actionPlan"] = {
        "nextStep": plan.next_step(),
        "owner": plan.owner_type,
        "review": plan.review_schedule[0].at if plan.review_schedule else "30-day",
        "validationFirst": plan.validation_first,
        "actions": [a.to_dict() for a in plan.actions[:4]],
        "successMetrics": plan.success_metrics.to_dict(),
    }


def inject_dashboard(dash: dict, plan: ExecutionPlan) -> list[str]:
    if not dash:
        return []
    dash["executionPlan"] = execution_plan_block(plan)
    dash["actionPlan"] = plan.card()                    # 39.9 Action Plan card
    _augment_card(dash.get("leadershipDecision"), plan)
    dl = dash.get("decisionLayer")
    if isinstance(dl, dict):
        _augment_card(dl.get("leadershipDecision"), plan)
    return [f"dashboard ← action plan ({plan.owner_type}, next: {plan.next_step()[:40]})"]


def inject_memo(memo: dict, plan: ExecutionPlan) -> list[str]:
    if not memo:
        return []
    memo["executionPlan"] = execution_plan_block(plan)
    _augment_card((memo.get("decisionLayer") or {}).get("leadershipDecision"), plan)
    secs = memo.get("sections")
    if isinstance(secs, list):
        paragraphs = _memo_paragraphs(plan)
        for s in secs:
            if isinstance(s, dict) and "execution plan" in str(s.get("title", "")).lower():
                s["paragraphs"] = paragraphs
                return ["memo 'Execution Plan' section upgraded"]
        # place after Expected Outcomes if present, else append
        idx = next((i + 1 for i, s in enumerate(secs)
                    if isinstance(s, dict) and "expected outcome" in str(s.get("title", "")).lower()),
                   len(secs))
        secs.insert(idx, {"title": "Execution Plan", "paragraphs": paragraphs})
        return ["memo 'Execution Plan' section added"]
    return ["memo ← execution plan"]


def inject_presentation(pres: dict, plan: ExecutionPlan) -> list[str]:
    if not pres:
        return []
    pres["executionPlan"] = execution_plan_block(plan)
    _augment_card((pres.get("decisionLayer") or {}).get("leadershipDecision"), plan)
    slides = pres.get("slides")
    if isinstance(slides, list):
        slides[:] = [s for s in slides if not (isinstance(s, dict)
                     and s.get("id") == "slide_execution_roadmap")]
        slide = _roadmap_slide(plan)
        idx = _roadmap_index(slides)
        slides.insert(idx, slide)
        pres["slideCount"] = len(slides)
        return ["presentation ← execution roadmap slide before Key Takeaways"]
    return ["presentation ← execution plan"]


# ── builders ──────────────────────────────────────────────────────────────────────

def _memo_paragraphs(plan: ExecutionPlan) -> list[str]:
    sm = plan.success_metrics
    if sm.note and not (sm.leading or sm.lagging):
        success_line = f"How success is measured: {sm.note}"
    else:
        lead = ", ".join(sm.leading) or "—"
        lag = ", ".join(sm.lagging) or "—"
        success_line = f"How success is measured: leading — {lead}; lagging — {lag}."
        if sm.note:
            success_line += f" ({sm.note})"
    reviews = "; ".join(f"{r.at} ({r.focus})" for r in plan.review_schedule) or "—"
    paras = [
        f"Objective: {plan.objective}",
        "What happens next: " + "; ".join(a.title for a in plan.actions[:4]) + ".",
        f"Who owns it: {plan.owner_type} (Leadership sponsors).",
        success_line,
        f"When leadership reviews progress: {reviews}.",
    ]
    if plan.validation_first:
        paras.insert(1, "This is a validate-first plan — prove the opportunity with a pilot "
                        "before committing major investment.")
    return paras


def _roadmap_slide(plan: ExecutionPlan) -> dict:
    return {
        "id": "slide_execution_roadmap",
        "type": "executionRoadmap",
        "title": "Execution Roadmap — The First 90 Days",
        "subtitle": f"{plan.decision} · Owner: {plan.owner_type} · {plan.time_horizon}",
        "objective": plan.objective,
        "owner": plan.owner_type,
        "validationFirst": plan.validation_first,
        "milestones": [m.to_dict() for m in plan.milestones],
        "successMetrics": plan.success_metrics.to_dict(),
        "reviewSchedule": [r.to_dict() for r in plan.review_schedule],
        "speakerNotes": plan.objective,
    }


def _roadmap_index(slides: list) -> int:
    """After Outcome Scenarios, before Key Takeaways (39.11)."""
    for i, s in enumerate(slides):
        if isinstance(s, dict) and s.get("id") == "slide_outcome_scenarios":
            return i + 1
    for i, s in enumerate(slides):
        if isinstance(s, dict) and (s.get("type") == "summary"
                                    or "takeaway" in str(s.get("title", "")).lower()):
            return i
    return len(slides)
