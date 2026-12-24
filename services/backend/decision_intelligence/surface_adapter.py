"""
Phase 37.8 / 37.9 / 37.10 — Decision Intelligence → surfaces.

Pure adapters that put the DecisionPackage on the dashboard, memo and presentation. The design
reuses the shared `decisionLayer` block (rendered identically on all three surfaces by the
frontend DecisionLayerPanel), so a single enrichment lights up every surface:

  • a `leadershipDecision` card is attached to `decisionLayer` (37.8 memo / 37.9 dashboard);
  • the canonical `decisionIntelligence` block is stamped on every surface for consistency/debug;
  • the presentation additionally gets a dedicated decision slide IMMEDIATELY BEFORE Key
    Takeaways (37.10).

Nothing here re-decides anything: it renders the package the engine already built from the
canonical decision.
"""
from __future__ import annotations

from .models import DecisionPackage


# ── blocks ──────────────────────────────────────────────────────────────────────────

def decision_intelligence_block(pkg: DecisionPackage) -> dict:
    return pkg.to_dict()


def leadership_decision_card(pkg: DecisionPackage) -> dict:
    """The Recommended Action / Why / Impact / Downside / Cost-of-Inaction / Confidence /
    Evidence payload the panel and the slide both render (37.8).

    v1.2 Task 4/8 — ``confidence``/``confidenceLabel`` stay as the raw score+label (unchanged,
    nothing here re-decides confidence), but the card now ALSO carries ``confidenceExplanation``
    (reasons/evidence-strength/how-to-improve, Task 4) and ``explainabilityCard`` (the full
    what/why/evidence/impact/risk/data-limitations chain, Task 8) — both built from fields the
    package already computed, previously dropped before reaching any surface."""
    from .explainability import confidence_explanation, explainability_card
    rec = pkg.recommended_option
    return {
        "recommendedAction": pkg.recommended_action,
        "why": (rec.description if rec else "") or (rec.rationale if rec else ""),
        "expectedImpact": (rec.expected_impact if rec else "") or pkg.expected_outcome,
        "expectedDownside": rec.expected_downside if rec else "",
        "costOfInaction": pkg.cost_of_inaction.summary if pkg.cost_of_inaction else "",
        "confidence": round(pkg.decision_confidence.score, 1) if pkg.decision_confidence else None,
        "confidenceLabel": pkg.decision_confidence.label if pkg.decision_confidence else "",
        "confidenceExplanation": confidence_explanation(pkg.decision_confidence),
        "impact": pkg.card()["impact"],
        "urgency": rec.urgency if rec else "moderate",
        "supportingEvidence": [e for e in (pkg.supporting_evidence or []) if (e or "").strip()],
        "alternativeAction": pkg.alternative_action,
        "sufficient": pkg.sufficient,
        "score": round(pkg.decision_score.overall_score, 2) if pkg.decision_score else None,
        "opportunities": [o.to_dict() for o in pkg.opportunities[:3]],
        "explainabilityCard": explainability_card(pkg),
    }


def _ensure_decision_layer(schema: dict) -> dict:
    dl = schema.get("decisionLayer")
    if not isinstance(dl, dict):
        dl = {}
        schema["decisionLayer"] = dl
    return dl


# ── per-surface injection ─────────────────────────────────────────────────────────

def inject_dashboard(dash: dict, pkg: DecisionPackage) -> list[str]:
    if not dash:
        return []
    card = leadership_decision_card(pkg)
    dash["decisionIntelligence"] = decision_intelligence_block(pkg)
    dash["leadershipDecision"] = card                       # 37.9 dashboard card
    _ensure_decision_layer(dash)["leadershipDecision"] = card
    return ["dashboard ← leadership decision card"]


def inject_memo(memo: dict, pkg: DecisionPackage) -> list[str]:
    if not memo:
        return []
    card = leadership_decision_card(pkg)
    memo["decisionIntelligence"] = decision_intelligence_block(pkg)
    _ensure_decision_layer(memo)["leadershipDecision"] = card
    changes = ["memo ← leadership decision card"]

    # 37.8 — upgrade the "Decision Required" section from binary A/B to the recommended-action form.
    secs = memo.get("sections")
    if isinstance(secs, list):
        paragraphs = _decision_paragraphs(pkg)
        replaced = False
        for s in secs:
            if isinstance(s, dict) and "decision" in str(s.get("title", "")).lower():
                s["title"] = "Decision Required"
                s["paragraphs"] = paragraphs
                replaced = True
                changes.append("memo 'Decision Required' section upgraded")
                break
        if not replaced:
            secs.append({"title": "Decision Required", "paragraphs": paragraphs})
            changes.append("memo 'Decision Required' section added")
    return changes


def inject_presentation(pres: dict, pkg: DecisionPackage) -> list[str]:
    if not pres:
        return []
    card = leadership_decision_card(pkg)
    pres["decisionIntelligence"] = decision_intelligence_block(pkg)
    _ensure_decision_layer(pres)["leadershipDecision"] = card
    changes = ["presentation ← leadership decision card"]

    slides = pres.get("slides")
    if isinstance(slides, list):
        # drop any previously-inserted Phase 37 slide, then place a fresh one immediately
        # before the summary / Key Takeaways slide (37.10).
        slides[:] = [s for s in slides if not (isinstance(s, dict)
                     and s.get("id") == "slide_leadership_decision")]
        slide = _decision_slide(pkg, card)
        idx = _summary_index(slides)
        slides.insert(idx, slide)
        pres["slideCount"] = len(slides)
        changes.append("presentation ← decision slide before Key Takeaways")
    return changes


# ── builders ──────────────────────────────────────────────────────────────────────

def _decision_paragraphs(pkg: DecisionPackage) -> list[str]:
    rec = pkg.recommended_option
    conf = (f"{pkg.decision_confidence.label} ({pkg.decision_confidence.score:.0f}/100)"
            if pkg.decision_confidence else "—")
    paras = [
        f"Recommended Action: {pkg.recommended_action}",
        f"Why: {(rec.description if rec else '') or pkg.headline}",
        f"Expected Impact: {(rec.expected_impact if rec else '') or pkg.expected_outcome}",
        f"Expected Downside: {rec.expected_downside if rec else ''}",
        f"Cost Of Inaction: {pkg.cost_of_inaction.summary if pkg.cost_of_inaction else ''}",
        f"Confidence: {conf}",
    ]
    if pkg.supporting_evidence:
        paras.append("Supporting Evidence: " + " ".join(pkg.supporting_evidence))
    return [p for p in paras if p.split(": ", 1)[-1].strip()]


def _decision_slide(pkg: DecisionPackage, card: dict) -> dict:
    return {
        "id": "slide_leadership_decision",
        "type": "decisionRecommendation",
        "title": "The Decision",
        "subtitle": pkg.recommended_action,
        "leadershipDecision": card,
        "speakerNotes": pkg.cost_of_inaction.summary if pkg.cost_of_inaction else "",
    }


def _summary_index(slides: list) -> int:
    for i, s in enumerate(slides):
        if isinstance(s, dict) and (s.get("type") == "summary"
                                    or "takeaway" in str(s.get("title", "")).lower()):
            return i
    return len(slides)
