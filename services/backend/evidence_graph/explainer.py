"""
Phase 37.5.7 — Decision Challenge Mode + confidence traceability.

`explain_decision` answers the three questions an executive actually asks: why this, why not the
alternative, and what would change my mind. Every answer is grounded in the evidence already in
the graph / decision package — when there is no evidence it says so (37.5.12), it does not argue.
"""
from __future__ import annotations

from .models import CONFIDENCE, CONFIDENCE_SOURCE


# ── 37.5.7 challenge mode ─────────────────────────────────────────────────────────────

def explain_decision(pkg, graph=None) -> dict:
    if not getattr(pkg, "sufficient", True):
        return {
            "whyThis": "Insufficient evidence available.",
            "whyNotAlternative": "No evidence supports preferring either path.",
            "whatWouldChange": ["More history, a material driver, a clear risk or a growth "
                                "signal would enable a high-confidence recommendation."],
            "evidence": [],
        }

    evidence = list(getattr(pkg, "supporting_evidence", None) or [])
    why_this = _why_this(pkg, evidence)
    why_not = _why_not(pkg)
    what_would_change = _what_would_change(pkg)
    return {
        "whyThis": why_this,
        "whyNotAlternative": why_not,
        "whatWouldChange": what_would_change,
        "evidence": evidence,
    }


def _why_this(pkg, evidence) -> str:
    rec = getattr(pkg, "recommended_option", None)
    reason = (rec.rationale if rec else "") or getattr(pkg, "headline", "")
    lead = f"Recommended: {pkg.recommended_action}."
    if reason:
        return f"{lead} {reason}"
    if evidence:
        return f"{lead} Supported by: {evidence[0]}"
    return lead


def _why_not(pkg) -> str:
    alt = getattr(pkg, "alternative_action", "") or "the alternative"
    archetype = getattr(pkg, "archetype", "") or ""
    if archetype == "strategic_stagnation":
        return (f"Why not {alt.lower()}? Because no organic growth signal exists, the largest "
                f"market is flat, and the evidence favours building new growth over optimising a "
                f"base that is already stable.")
    inaction = getattr(pkg, "cost_of_inaction", None)
    tail = f" {inaction.summary}" if inaction is not None and getattr(inaction, "summary", "") else ""
    return (f"Why not {alt.lower()}? The evidence points to the recommended action; "
            f"the alternative leaves the identified signal unaddressed.{tail}")


def _what_would_change(pkg) -> list[str]:
    """Honest, archetype-keyed: the evidence that would FLIP the call — framed as conditionals."""
    archetype = getattr(pkg, "archetype", "") or ""
    out: list[str] = []
    if archetype == "strategic_stagnation":
        out = ["A sustained decline (rather than a flat trajectory) would shift the priority to "
               "defending the base.",
               "A concentrated, durable growth driver emerging in the existing base would favour "
               "doubling down rather than building new."]
    elif archetype in ("growth_concentration", "growth_acceleration"):
        out = ["Evidence that the lead driver is weakening would shift toward diversification.",
               "A material new risk to the concentrated driver would change the call."]
    elif archetype in ("controlled_decline", "structural_risk", "turnaround_required"):
        out = ["A reversal in the negative trend, confirmed over several periods, would relax the "
               "urgency.",
               "Evidence the deterioration is a one-off (not structural) would favour monitoring."]
    else:
        out = ["A single dominant driver emerging from the currently mixed picture would sharpen "
               "the recommendation."]
    return out


# ── 37.5.5 confidence traceability ────────────────────────────────────────────────────

def confidence_traceability(pkg) -> dict:
    dc = getattr(pkg, "decision_confidence", None)
    if dc is None:
        return {"available": False, "note": "Confidence source unavailable.", "sources": []}
    sources = []
    for key, label in (("forecast_confidence", "Forecast Confidence"),
                       ("entity_confidence", "Entity Confidence"),
                       ("risk_certainty", "Risk Confidence"),
                       ("opportunity_quality", "Opportunity Confidence")):
        val = getattr(dc, key, None)
        if val is not None:
            sources.append({"source": label, "value": round(float(val), 1)})
    return {
        "available": True,
        "score": round(dc.score, 1),
        "label": dc.label,
        "sources": sources,
        "reasons": list(getattr(dc, "reasons", []) or []),
    }


# ── evidence list for surfaces (numbered, prose-free — 37.5.9) ─────────────────────────

def evidence_items(graph) -> list[str]:
    """The distinct supporting-signal titles backing the recommendation (no prose)."""
    rec = graph.recommendation_node()
    if rec is None or not getattr(graph, "sufficient", True):
        return []
    items: list[str] = []
    for n in graph.supporting_nodes(rec.id):
        if n.type in (CONFIDENCE, CONFIDENCE_SOURCE):
            continue
        items.append(n.title)
    # de-dup preserving order
    seen, out = set(), []
    for it in items:
        k = it.lower().strip()
        if k and k not in seen:
            seen.add(k)
            out.append(it)
    return out
