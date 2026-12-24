"""
Phase 38.8 / 38.9 / 38.10 — Outcome model → surfaces.

  • dashboard  — an Expected Outcome card (recommended action → expected outcome, confidence,
                 time horizon) + the scenarios on the leadership decision card;
  • memo       — an "Expected Outcomes" section (If we act: best/base/worst · If we do nothing);
  • deck       — an "Outcome Scenarios" slide IMMEDIATELY AFTER the decision recommendation.

Plus the canonical `outcomeModel` block on every surface. Honest: when the model is uncertain
the surfaces render the uncertainty verdict, never an invented upside (38.11).
"""
from __future__ import annotations

from .models import OutcomeModel


def outcome_block(model: OutcomeModel) -> dict:
    return model.to_dict()


def _augment_card(card: dict, model: OutcomeModel) -> None:
    if not isinstance(card, dict):
        return
    card["expectedOutcome"] = model.scenario.expected_outcome
    card["timeHorizon"] = model.scenario.time_horizon
    card["outcomeScenarios"] = {
        "best": model.scenario.best_case, "base": model.scenario.base_case,
        "worst": model.scenario.worst_case, "uncertain": model.uncertain}
    card["inactionExpansion"] = model.inaction_expansion
    card["executiveQuestions"] = model.questions


def inject_dashboard(dash: dict, model: OutcomeModel) -> list[str]:
    if not dash:
        return []
    dash["outcomeModel"] = outcome_block(model)
    dash["expectedOutcome"] = model.card()              # 38.8 Expected Outcome card
    _augment_card(dash.get("leadershipDecision"), model)
    dl = dash.get("decisionLayer")
    if isinstance(dl, dict):
        _augment_card(dl.get("leadershipDecision"), model)
    return ["dashboard ← expected outcome card"]


def inject_memo(memo: dict, model: OutcomeModel) -> list[str]:
    if not memo:
        return []
    memo["outcomeModel"] = outcome_block(model)
    _augment_card((memo.get("decisionLayer") or {}).get("leadershipDecision"), model)
    secs = memo.get("sections")
    if isinstance(secs, list):
        paragraphs = _memo_paragraphs(model)
        for s in secs:
            if isinstance(s, dict) and "expected outcome" in str(s.get("title", "")).lower():
                s["paragraphs"] = paragraphs
                return ["memo 'Expected Outcomes' section upgraded"]
        # place it right after the Decision Required section if present, else append
        idx = next((i + 1 for i, s in enumerate(secs)
                    if isinstance(s, dict) and "decision" in str(s.get("title", "")).lower()),
                   len(secs))
        secs.insert(idx, {"title": "Expected Outcomes", "paragraphs": paragraphs})
        return ["memo 'Expected Outcomes' section added"]
    return ["memo ← outcome model"]


def inject_presentation(pres: dict, model: OutcomeModel) -> list[str]:
    if not pres:
        return []
    pres["outcomeModel"] = outcome_block(model)
    _augment_card((pres.get("decisionLayer") or {}).get("leadershipDecision"), model)
    slides = pres.get("slides")
    if isinstance(slides, list):
        slides[:] = [s for s in slides if not (isinstance(s, dict)
                     and s.get("id") == "slide_outcome_scenarios")]
        slide = _outcome_slide(model)
        idx = _after_decision_index(slides)
        slides.insert(idx, slide)
        pres["slideCount"] = len(slides)
        return ["presentation ← outcome scenarios slide after decision recommendation"]
    return ["presentation ← outcome model"]


# ── builders ──────────────────────────────────────────────────────────────────────

def _memo_paragraphs(model: OutcomeModel) -> list[str]:
    if model.insufficient:
        return ["Outcome uncertain — insufficient evidence to estimate impact.",
                "If we do nothing: " + (model.inaction_expansion[0] if model.inaction_expansion else "")]
    s = model.scenario
    paras = ["If we act:",
             f"Best — {s.best_case}",
             f"Base — {s.base_case}",
             f"Worst — {s.worst_case}",
             f"Expected — {s.expected_outcome} (confidence {s.confidence}, horizon {s.time_horizon})."]
    if model.uncertain:
        paras.append("Confidence is low — treat these scenarios as directional, not point estimates.")
    paras.append("If we do nothing: " + " ".join(model.inaction_expansion))
    return paras


def _outcome_slide(model: OutcomeModel) -> dict:
    s = model.scenario
    return {
        "id": "slide_outcome_scenarios",
        "type": "outcomeScenarios",
        "title": "What To Expect If We Act",
        "subtitle": f"{s.name} · {s.confidence} confidence · {s.time_horizon}",
        "cases": [c.to_dict() for c in model.cases],
        "expectedOutcome": s.expected_outcome,
        "inactionExpansion": model.inaction_expansion,
        "uncertain": model.uncertain,
        "insufficient": model.insufficient,
        "speakerNotes": model.questions.get("whatToExpect", ""),
    }


def _after_decision_index(slides: list) -> int:
    """Position immediately AFTER the decision recommendation slide (38.10), else before
    the summary, else at the end."""
    for i, s in enumerate(slides):
        if isinstance(s, dict) and (s.get("id") == "slide_leadership_decision"
                                    or s.get("type") == "decisionRecommendation"):
            return i + 1
    for i, s in enumerate(slides):
        if isinstance(s, dict) and (s.get("type") == "summary"
                                    or "takeaway" in str(s.get("title", "")).lower()):
            return i
    return len(slides)
