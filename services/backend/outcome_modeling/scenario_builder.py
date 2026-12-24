"""
Phase 38.4 / 38.6 / 38.7 — scenario assembly, inaction expansion, executive Q&A.

build_scenarios() turns a DecisionPackage into an OutcomeModel: three qualitative cases, a
decision-impact translation, a tangible cost-of-inaction expansion, and the five executive
questions. It reuses the Phase 37.5 evidence-graph challenge mode for "why this / why not the
alternative" rather than re-deriving them — one reasoning, reused.
"""
from __future__ import annotations

from .confidence import case_likelihoods, outcome_confidence, time_horizon
from .models import BASE, BEST, DecisionImpact, OutcomeModel, OutcomeScenario, WORST
from .simulator import simulate_cases


def build_scenarios(pkg, *, graph=None) -> OutcomeModel:
    metric = getattr(pkg, "metric", "Revenue")
    archetype = getattr(pkg, "archetype", "") or ""
    action = getattr(pkg, "recommended_action", "Act on the identified signal")
    label, score, uncertain = outcome_confidence(pkg)
    sufficient = getattr(pkg, "sufficient", True)
    entity, opp_weak = _lead_opportunity(pkg)

    likelihoods = case_likelihoods(label, uncertain)
    cases = simulate_cases(archetype=archetype, metric=metric, entity=entity,
                           confidence_label=label, sufficient=sufficient,
                           likelihoods=likelihoods, opportunity_weak=opp_weak)
    by = {c.label: c for c in cases}
    horizon = time_horizon(action) if sufficient else "Unknown"

    expected = by[BASE].narrative
    scenario = OutcomeScenario(
        name=action,
        description=(getattr(pkg, "headline", "") or getattr(pkg, "expected_outcome", "")),
        expected_outcome=expected,
        best_case=by[BEST].narrative, base_case=by[BASE].narrative, worst_case=by[WORST].narrative,
        confidence=label, time_horizon=horizon)

    impact = _impact(pkg, scenario, by, label, horizon, graph, sufficient)
    inaction_expansion = expand_inaction(pkg)
    questions = answer_all(pkg, scenario, by, inaction_expansion, graph)

    return OutcomeModel(metric=metric, scenario=scenario, cases=cases, impact=impact,
                        inaction_expansion=inaction_expansion, questions=questions,
                        uncertain=uncertain or not sufficient, insufficient=not sufficient)


# ── 38.3 decision impact ──────────────────────────────────────────────────────────

def _impact(pkg, scenario, by, label, horizon, graph, sufficient) -> DecisionImpact:
    inaction = getattr(pkg, "cost_of_inaction", None)
    benefit = by[BEST].upside if sufficient else "Outcome uncertain — insufficient evidence."
    return DecisionImpact(
        recommended_action=scenario.name,
        expected_benefit=benefit,
        cost_of_inaction=(inaction.summary if inaction is not None else ""),
        expected_time_to_effect=horizon,
        confidence=label,
        evidence_links=_evidence_links(pkg, graph))


def _evidence_links(pkg, graph) -> list[str]:
    if graph is not None:
        try:
            from evidence_graph import evidence_items
            items = evidence_items(graph)
            if items:
                return items
        except Exception:
            pass
    return list(getattr(pkg, "supporting_evidence", None) or [])


# ── 38.6 cost-of-inaction expansion (make it tangible) ──────────────────────────────

def expand_inaction(pkg) -> list[str]:
    inaction = getattr(pkg, "cost_of_inaction", None)
    if inaction is None or not getattr(pkg, "sufficient", True):
        return ["Outcome uncertain — the cost of inaction cannot be estimated on current evidence."]
    archetype = getattr(pkg, "archetype", "") or ""
    metric = getattr(pkg, "metric", "Revenue")
    bullets: list[str] = []
    if archetype == "strategic_stagnation":
        bullets = [f"The business remains flat — {metric} does not grow.",
                   "No durable growth engine forms."]
    elif archetype in ("controlled_decline", "structural_risk", "turnaround_required"):
        bullets = [f"{metric} continues to deteriorate.",
                   "The underlying pressure compounds the longer it is left."]
    elif archetype in ("growth_concentration", "growth_acceleration"):
        bullets = ["Growth stays dependent on a single driver.",
                   "Concentration risk is carried with no offset."]
    else:
        bullets = [f"The current {metric} trajectory persists.",
                   "The opportunity to shape the outcome is deferred."]
    # name the weakening opportunity, if any
    opps = getattr(pkg, "opportunities", None) or []
    if opps:
        bullets.append(f"The emerging {opps[0].entity} opportunity may weaken if it is not resourced.")
    return bullets


# ── 38.7 executive question mode ────────────────────────────────────────────────────

def answer_all(pkg, scenario, by, inaction_expansion, graph) -> dict:
    if not getattr(pkg, "sufficient", True):
        msg = "Insufficient evidence available to answer with confidence."
        return {"whyThis": msg, "whyNow": msg, "whatIfWeWait": msg,
                "whatIfAlternative": msg, "whatToExpect": msg}

    challenge = _challenge(pkg, graph)
    inaction = getattr(pkg, "cost_of_inaction", None)
    severity = getattr(inaction, "severity", "moderate") if inaction is not None else "moderate"
    why_now = _why_now(pkg, severity)
    wait = ("If we wait: " + " ".join(inaction_expansion)) if inaction_expansion else \
           "If we wait, the current trajectory persists."
    alt = challenge.get("whyNotAlternative") or \
        f"The alternative — {getattr(pkg, 'alternative_action', 'holding')} — leaves the signal unaddressed."
    expect = (f"Realistically: {scenario.expected_outcome} "
              f"(confidence {scenario.confidence}, horizon {scenario.time_horizon}).")
    return {
        "whyThis": challenge.get("whyThis") or f"Recommended: {scenario.name}.",
        "whyNow": why_now,
        "whatIfWeWait": wait,
        "whatIfAlternative": alt,
        "whatToExpect": expect,
    }


def answer_executive_question(pkg, question: str, *, model: OutcomeModel | None = None,
                              graph=None) -> str:
    """38.7 — answer one of the five standard executive questions (intent-matched)."""
    qs = model.questions if model is not None else answer_all(
        pkg, *_min_scenario(pkg), expand_inaction(pkg), graph)
    low = (question or "").lower()
    if "wait" in low or "do nothing" in low or "don't" in low:
        return qs["whatIfWeWait"]
    if "alternative" in low or "instead" in low or "other option" in low:
        return qs["whatIfAlternative"]
    if "now" in low or "urgent" in low or "timing" in low:
        return qs["whyNow"]
    if "expect" in low or "outcome" in low or "result" in low:
        return qs["whatToExpect"]
    return qs["whyThis"]


# ── helpers ─────────────────────────────────────────────────────────────────────────

def _challenge(pkg, graph) -> dict:
    if graph is not None:
        try:
            from evidence_graph import explain_decision
            return explain_decision(pkg, graph)
        except Exception:
            pass
    rec = getattr(pkg, "recommended_option", None)
    return {"whyThis": (f"Recommended: {getattr(pkg, 'recommended_action', '')}. "
                        + ((rec.rationale if rec else "") or "")).strip(),
            "whyNotAlternative": (f"The alternative — {getattr(pkg, 'alternative_action', 'holding')} "
                                  f"— leaves the identified signal unaddressed.")}


def _why_now(pkg, severity: str) -> str:
    opps = getattr(pkg, "opportunities", None) or []
    tail = (f" The emerging {opps[0].entity} opportunity is time-sensitive." if opps else "")
    if severity in ("high", "critical"):
        return ("Now, because the cost of waiting is material and rising — delay compounds the "
                "downside." + tail)
    return ("Now, because acting while the business is stable is cheaper than acting once the "
            "trajectory has already turned." + tail)


def _lead_opportunity(pkg):
    opps = getattr(pkg, "opportunities", None) or []
    if not opps:
        return None, False
    top = opps[0]
    weak = float(getattr(top, "confidence", 1.0) or 1.0) < 0.55 \
        or float(getattr(top, "opportunity_score", 10.0) or 10.0) < 4.0
    return getattr(top, "entity", None), weak


def _min_scenario(pkg):
    """Build the (scenario, by) pair without a graph, for the standalone question path."""
    m = build_scenarios(pkg)
    return m.scenario, {c.label: c for c in m.cases}
