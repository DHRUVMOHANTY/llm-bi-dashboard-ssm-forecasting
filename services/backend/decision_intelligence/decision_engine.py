"""
Phase 37.6 — the Decision Engine.

`build_decision_package()` assembles the one answer leadership needs: a recommended action, the
alternative, the cost of doing nothing, the confidence, the supporting evidence, a six-dimension
score, and the expected outcome.

The cardinal discipline: the recommended action is SEEDED BY THE CANONICAL DECISION (Phase 36
Narrative Authority), never re-invented. Phase 36 already locked one decision across every
surface; Phase 37 elaborates it. If we authored a different recommendation here we would
re-break the cross-surface consistency Phases 34–36 fixed. So this engine ranks, scores, costs
and explains the canonical choice — it does not choose a different one.

Honesty (37.11 / 37.12): with no stasis, no concentrated cause, no material risk, no scored
recommendation and no ranked opportunity, the package resolves to "Insufficient evidence for a
high-confidence recommendation." — no fabricated action, urgency, or confidence.
"""
from __future__ import annotations

from .confidence import decision_confidence
from .inaction import cost_of_inaction
from .models import DecisionConfidence, DecisionOption, DecisionPackage, DecisionScore, InactionRisk
from .opportunity_ranker import rank_opportunities
from .scoring import score_decision


def _enrich_pkg(pkg: DecisionPackage, adapter, metric: str) -> None:
    """55C: enrich the decision package in place (additive, definitional, idempotent). Guard against
    import cycle: narrative_enrichment → decision_intelligence would be a cycle, so this always
    imports lazily inside the helper, never at module level."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return
    try:
        from narrative_enrichment import enrich_decision_package
        enrich_decision_package(pkg, adapter, metric=metric)
    except Exception:
        pass

_MIN_REC_SCORE = 0.18
_MIN_RISK_SEVERITY = 0.40


# ── business-context traceability (Phase 54D — adapter-only, read-only) ───────────────

def _business_context_from_adapter(adapter) -> dict | None:
    """Assemble additive, read-only business-context traceability using ONLY the Narrative
    Adapter's public interfaces (Phase 54B) — domain, executive decisions, executive reasoning,
    business rules, resolved KPIs, confidence and the per-object lineage each carries.

    Returns ``None`` when the adapter is absent, disabled or unavailable (feature-flag OFF), so the
    decision package is byte-identical to the pre-wiring path. Decision Intelligence consumes the
    adapter's public interfaces only (duck-typed — no hard EKL import); it never touches the context
    object's internals, generates no recommendation, changes no ranking, applies no heuristic and
    calls no LLM. It only surfaces authored business context alongside the unchanged decision."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return None
    domain = adapter.business_domain()
    expl = adapter.explainability()
    return {
        "source": "narrative_adapter",
        "domain": domain.to_dict() if domain else None,
        "executiveDecisions": [d.to_dict() for d in adapter.executive_decisions()],
        "executiveReasoning": [r.to_dict() for r in adapter.executive_reasoning()],
        "businessRules": [r.to_dict() for r in adapter.business_rules()],
        "resolvedKpis": [k.to_dict() for k in adapter.resolved_kpis()],
        "explainability": expl.to_dict() if expl else None,
        "confidence": adapter.confidence(),
    }


# ── public API ──────────────────────────────────────────────────────────────────────

def build_decision_package(*, metric: str | None = None, authority=None, rc=None,
                           bundle=None, recommendations=None, ranking=None,
                           adapter=None) -> DecisionPackage:
    """Assemble the leadership DecisionPackage from the canonical decision.

    ``adapter`` — an optional Phase 54B Narrative Adapter (feature-flagged; default ``None``). When
    supplied and available, its authored business context is attached to the package as read-only
    traceability ONLY; it does NOT change the recommended action, alternative, ranking, scoring,
    confidence, evidence or any wording. When omitted or disabled the package is byte-identical to
    the pre-54D output."""
    metric = metric or getattr(rc, "metric", None) or "Revenue"
    figures = getattr(bundle, "figures", None)
    forecasts = getattr(bundle, "forecasts", None) or {}
    risks = list(getattr(bundle, "risks", None) or [])

    if recommendations is None:
        recommendations = _recommendations(bundle, ranking)
    top_rec = recommendations[0] if recommendations else None

    opportunities = rank_opportunities(rc, metric=metric)

    # ── evidence sufficiency gate (37.11 / 37.12) ───────────────────────────────────
    has_stasis = bool(getattr(getattr(rc, "stasis", None), "is_stasis", False))
    has_chain = bool(getattr(getattr(rc, "chain", None), "causes", None))
    has_risk = any(float(_g(r, "severity", 0.0) or 0.0) >= _MIN_RISK_SEVERITY for r in risks)
    has_rec = any(float(_g(r, "score", 0.0) or 0.0) >= _MIN_REC_SCORE for r in recommendations)
    has_opp = bool(opportunities)
    sufficient = has_stasis or has_chain or has_risk or has_rec or has_opp

    inaction = cost_of_inaction(metric=metric, rc=rc, figures=figures,
                                forecasts=forecasts, risks=risks)
    drivers = list(getattr(bundle, "drivers", None) or [])
    dconf = decision_confidence(metric=metric, rc=rc, figures=figures, forecasts=forecasts,
                                risks=risks, opportunities=opportunities, drivers=drivers,
                                adapter=adapter)

    # 54D wiring: read-only, additive business context from the adapter (None → byte-identical).
    # Computed after every decision input is fixed, so it can never feed scoring/ranking/evidence.
    business_ctx = _business_context_from_adapter(adapter)

    if not sufficient:
        pkg = _insufficient(metric, inaction, dconf, opportunities,
                            archetype=getattr(authority, "archetype", "") or "",
                            headline=getattr(authority, "headline", "") or "")
        pkg.business_context = business_ctx
        _enrich_pkg(pkg, adapter, metric)
        return pkg

    # ── recommended / alternative from the CANONICAL decision ───────────────────────
    recommended_action, alternative_action, decision_reason, supporting = _canonical(
        authority, top_rec)

    fig = figures.get(metric) if (figures is not None and hasattr(figures, "get")) else None
    score = score_decision(action=recommended_action, recommendation=top_rec, inaction=inaction,
                           decision_confidence=dconf, forecast=forecasts.get(metric),
                           figure=fig, ranking=ranking, metric=metric, authority=authority)

    evidence = _evidence(authority, rc, inaction, top_rec, opportunities, supporting)
    expected_outcome = _expected_outcome(metric, top_rec, forecasts.get(metric), rc)
    downside = _downside(recommended_action, alternative_action, top_rec)

    rec_opt = DecisionOption(
        title=recommended_action, description=decision_reason,
        expected_impact=expected_outcome, expected_downside=downside,
        confidence=dconf.score / 100.0, urgency=_urgency_label(top_rec, inaction),
        supporting_evidence=evidence, score=score.overall_score,
        rationale=getattr(authority, "executive_position", "") or decision_reason)
    alt_opt = DecisionOption(
        title=alternative_action,
        description="The path not taken on current evidence.",
        expected_downside=f"Defers acting on: {recommended_action.lower()}.",
        confidence=max(0.0, (dconf.score / 100.0) - 0.2),
        urgency="low", rationale=decision_reason)

    pkg = DecisionPackage(
        metric=metric, sufficient=True,
        recommended_action=recommended_action, alternative_action=alternative_action,
        cost_of_inaction=inaction, decision_confidence=dconf, decision_score=score,
        expected_outcome=expected_outcome, supporting_evidence=evidence,
        recommended_option=rec_opt, alternative_option=alt_opt,
        opportunities=opportunities,
        archetype=getattr(authority, "archetype", "") or "",
        headline=getattr(authority, "headline", "") or "")
    pkg.business_context = business_ctx
    _enrich_pkg(pkg, adapter, metric)
    return pkg


# ── canonical-decision extraction (never re-invent the recommendation) ───────────────

def _canonical(authority, top_rec) -> tuple[str, str, str, list[str]]:
    decision = getattr(authority, "decision", None)
    if decision is not None:
        chosen = (getattr(decision, "chosen", "A") or "A").upper()
        opt_a = getattr(decision, "option_a", "") or ""
        opt_b = getattr(decision, "option_b", "") or ""
        reason = getattr(decision, "reason", "") or ""
        supporting = list(getattr(decision, "supporting", None) or [])
        if chosen == "B":
            return opt_b, opt_a, reason, supporting
        return opt_a, opt_b, reason, supporting
    # No authority → fall back to the top evidence-backed recommendation (still not invented:
    # the recommendation_engine derived it from drivers/risks/forecasts).
    if top_rec is not None:
        action = _g(top_rec, "action") or _g(top_rec, "title") or "Act on the identified signal"
        return (action, "Hold and monitor before committing capital",
                _g(top_rec, "rationale") or "", list(_g(top_rec, "supporting_forecasts") or []))
    return ("Act on the identified signal", "Hold and monitor", "", [])


# ── insufficient-evidence package (37.11 / 37.12) ────────────────────────────────────

_INSUFFICIENT = "Insufficient evidence for a high-confidence recommendation."


def _insufficient(metric, inaction: InactionRisk, dconf: DecisionConfidence,
                  opportunities, *, archetype: str, headline: str) -> DecisionPackage:
    score = DecisionScore.compute(impact=3.0, confidence=min(4.0, dconf.score / 10.0),
                                  urgency=2.0, reversibility=8.0, execution_difficulty=8.0,
                                  strategic_alignment=4.0)
    # never fabricate urgency/confidence on a thin dataset
    dconf.label = "Low"
    dconf.score = min(dconf.score, 40.0)
    rec_opt = DecisionOption(
        title=_INSUFFICIENT,
        description=("No material driver, risk, stasis verdict or opportunity is present to "
                     "support a high-confidence strategic action."),
        expected_impact="Gather more data before committing capital.",
        expected_downside="Acting without evidence risks misallocating resources.",
        confidence=dconf.score / 100.0, urgency="low",
        supporting_evidence=[], score=score.overall_score,
        rationale="Honesty over fabrication: the data does not yet support a directional call.")
    return DecisionPackage(
        metric=metric, sufficient=False,
        recommended_action=_INSUFFICIENT,
        alternative_action="Commission additional data before deciding",
        cost_of_inaction=inaction, decision_confidence=dconf, decision_score=score,
        expected_outcome="No high-confidence outcome can be projected from current evidence.",
        supporting_evidence=[], recommended_option=rec_opt, alternative_option=None,
        opportunities=opportunities, archetype=archetype, headline=headline,
        insufficient_reason=_INSUFFICIENT)


# ── evidence / outcome / downside helpers ────────────────────────────────────────────

def _evidence(authority, rc, inaction, top_rec, opportunities, supporting) -> list[str]:
    out: list[str] = []
    for s in supporting:
        out.append(str(s))
    stasis = getattr(rc, "stasis", None)
    if stasis is not None and getattr(stasis, "is_stasis", False) and getattr(stasis, "headline", ""):
        out.append(stasis.headline)
    chain = getattr(rc, "chain", None)
    if chain is not None and getattr(chain, "causes", None):
        c = chain.causes[0]
        out.append(f"{getattr(c, 'entity', '')} {getattr(c, 'behavior', '')} ({getattr(c, 'contribution', '')}).")
    if inaction and inaction.forecast_support:
        out.append(inaction.forecast_support)
    if top_rec is not None and (_g(top_rec, "rationale")):
        out.append(_g(top_rec, "rationale"))
    if opportunities:
        o = opportunities[0]
        out.append(f"Lead opportunity: {o.entity} ({o.dimension}) — {o.reason}.")
    # dedup preserving order, drop empties + scrub legacy/contradictory evidence
    is_stasis = bool(getattr(stasis, "is_stasis", False))
    seen, clean = set(), []
    for e in out:
        e = (e or "").strip()
        if not e or e.lower() in seen or _evidence_blocked(e, is_stasis):
            continue
        seen.add(e.lower())
        clean.append(e)
    return clean[:6]


# Legacy metric-level phrases (Phase 35 banned list) must not survive into the structured
# evidence; under stasis a high-confidence "decline X%" forecast also contradicts the flat verdict.
_BANNED_EVIDENCE = (
    "depends almost entirely on volume", "reversal in volume would", "drove 100",
    "100% of the change", "build secondary", "investigate what powered",
    "relies on volume", "rests on volume",
)


def _evidence_blocked(text: str, is_stasis: bool) -> bool:
    low = text.lower()
    if any(b in low for b in _BANNED_EVIDENCE):
        return True
    if is_stasis and ("projected to decline" in low or "will decline" in low
                      or "further decline" in low):
        return True
    return False


def _expected_outcome(metric, top_rec, forecast, rc) -> str:
    is_stasis = bool(getattr(getattr(rc, "stasis", None), "is_stasis", False))
    # Under stasis the scenario numbers describe a flat, noisy series — citing them produces the
    # meaningless "(~130) best / (~134) worst" pair (worst ≥ best, both immaterial). Lead with the
    # qualitative stasis outcome instead.
    if is_stasis:
        return ("Establishing a durable growth engine is the only path out of the flat trajectory; "
                "without it the business stays where it is.")
    if top_rec is not None and _g(top_rec, "expected_impact"):
        return _g(top_rec, "expected_impact")
    best = _g(forecast, "scenario_best")
    worst = _g(forecast, "scenario_worst")
    # Only cite scenario figures when they are well-formed: present, correctly ordered
    # (best above worst) and materially separated. Otherwise the numbers mislead.
    if (best is not None and worst is not None
            and best > worst and (best - worst) >= 1.0):
        return f"Moves {metric} toward the best case (~{best:,.0f}) and away from the worst (~{worst:,.0f})."
    return f"Improves the trajectory of {metric} relative to the do-nothing path."


def _downside(recommended_action, alternative_action, top_rec) -> str:
    low = (recommended_action or "").lower()
    if "build" in low or "invest" in low or "restructure" in low:
        base = "Execution risk and near-term resource diversion before the payoff lands."
    elif "diversif" in low or "broaden" in low:
        base = "Near-term performance drag while the base is broadened."
    elif "double" in low:
        base = "Increases concentration risk if the bet does not pay off."
    elif "monitor" in low or "hold" in low:
        base = "Cedes time — the window to act may narrow while monitoring."
    else:
        base = "Carries the usual execution risk of any strategic shift."
    return f"{base} Forgoes the alternative: {alternative_action.lower()}."


def _urgency_label(top_rec, inaction) -> str:
    u = _g(top_rec, "urgency")
    if u:
        return str(u)
    return {"critical": "critical", "high": "high", "moderate": "moderate",
            "low": "low"}.get(getattr(inaction, "severity", "moderate"), "moderate")


# ── recommendations source (consume the existing engine) ─────────────────────────────

def _recommendations(bundle, ranking):
    if bundle is None:
        return []
    # Prefer recommendations already on the bundle; else run the existing forecast-aware engine.
    existing = getattr(bundle, "recommendations_v2", None)
    if existing:
        return list(existing)
    try:
        from recommendation_engine import recommendations_from_bundle
        return list(recommendations_from_bundle(bundle, ranking=ranking) or [])
    except Exception:
        return []


def _g(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)
