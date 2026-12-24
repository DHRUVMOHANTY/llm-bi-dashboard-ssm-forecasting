"""
Phase 37.5.3 — build the evidence graph.

Assembles the lineage that justifies the decision, from already-computed structured intelligence.
The decision package is the spine; the entity root cause, the ranked opportunities, the
cost-of-inaction and the confidence components are the evidence. Nodes are typed from the
STRUCTURED objects (not by parsing prose), so the typing is honest and robust.

Honesty (37.5.12): an insufficient decision produces only the decision node and the verdict
"Insufficient evidence available." — no fabricated findings, no invented links.
"""
from __future__ import annotations

from .models import (
    CONFIDENCE, CONFIDENCE_SOURCE, CONTRIBUTES_TO, DECISION, DERIVED_FROM, DRIVER,
    EvidenceChain, EvidenceGraph, EvidenceNode, FINDING, FORECAST, OPPORTUNITY,
    RECOMMENDATION, RISK, SUPPORTS,
)


def build_evidence_graph(*, pkg, rc=None, authority=None, bundle=None) -> EvidenceGraph:
    g = EvidenceGraph()
    metric = getattr(pkg, "metric", None) or getattr(rc, "metric", "Revenue")

    # ── decision + recommendation spine (always present) ────────────────────────────
    dec_id = g.add_node(EvidenceNode(
        id="decision", type=DECISION, title="Leadership Decision",
        description=getattr(pkg, "headline", "") or "",
        confidence=_conf01(getattr(getattr(pkg, "decision_confidence", None), "score", None)),
        source="decision_package"))

    if not getattr(pkg, "sufficient", True):
        g.sufficient = False
        g.note = "Insufficient evidence available."
        g.chain = EvidenceChain(decision=dec_id)
        return g

    rec_id = g.add_node(EvidenceNode(
        id="recommendation", type=RECOMMENDATION, title=pkg.recommended_action,
        description=getattr(getattr(pkg, "recommended_option", None), "description", "") or "",
        confidence=_conf01(getattr(getattr(pkg, "decision_confidence", None), "score", None)),
        source="decision_package"))
    g.add_edge(rec_id, dec_id, DERIVED_FROM)

    chain = EvidenceChain(decision=dec_id)

    # ── findings from the entity root cause ─────────────────────────────────────────
    stasis = getattr(rc, "stasis", None)
    if stasis is not None and getattr(stasis, "is_stasis", False):
        f_flat = g.add_node(EvidenceNode(
            id="finding_flat", type=FINDING,
            title=f"{metric} has been effectively flat",
            description=getattr(stasis, "headline", ""),
            confidence=_conf01(getattr(stasis, "confidence", None), already01=True),
            source="stasis"))
        # the engine's own conclusion: flat business ⇒ no durable growth engine
        f_engine = g.add_node(EvidenceNode(
            id="finding_no_engine", type=FINDING,
            title="No durable growth engine",
            description="A flat multi-year trajectory means no organic growth engine has formed.",
            confidence=_conf01(getattr(stasis, "confidence", None), already01=True),
            source="stasis"))
        g.add_edge(f_flat, f_engine, SUPPORTS)
        g.add_edge(f_engine, rec_id, SUPPORTS)
        chain.finding = f_flat
        chain.driver = f_engine

    chainobj = getattr(rc, "chain", None)
    if chainobj is not None and getattr(chainobj, "causes", None):
        c = chainobj.causes[0]
        d_id = g.add_node(EvidenceNode(
            id="driver_cause", type=DRIVER,
            title=f"{getattr(c, 'entity', '')} {getattr(c, 'behavior', '')}".strip(),
            description=getattr(c, "contribution", ""),
            confidence=_conf01(getattr(c, "confidence", None), already01=True),
            source="entity_cause"))
        g.add_edge(d_id, rec_id, SUPPORTS)
        chain.finding = chain.finding or d_id
        chain.driver = chain.driver or d_id

    # ── ranked opportunities ────────────────────────────────────────────────────────
    for i, o in enumerate(getattr(pkg, "opportunities", None) or []):
        o_id = g.add_node(EvidenceNode(
            id=f"opportunity_{i}", type=OPPORTUNITY,
            title=f"{o.entity} opportunity",
            description=o.reason, confidence=_conf01(o.confidence, already01=True),
            source="entity_opportunity"))
        g.add_edge(o_id, rec_id, CONTRIBUTES_TO)
        if i == 0:
            chain.opportunity = o_id

    # ── forecast (only when a real forecast exists; stasis ≠ forecast) ───────────────
    # Stasis is authoritative: a flat business must not carry a contradictory "decline X%"
    # forecast node as evidence for building growth.
    stasis_now = stasis is not None and getattr(stasis, "is_stasis", False)
    fnode = None if stasis_now else _forecast_node(metric, bundle)
    if fnode is not None:
        g.add_node(fnode)
        g.add_edge(fnode.id, rec_id, SUPPORTS)
        chain.forecast = fnode.id

    # ── cost of inaction → the risk of doing nothing ────────────────────────────────
    inaction = getattr(pkg, "cost_of_inaction", None)
    if inaction is not None and getattr(inaction, "summary", ""):
        r_id = g.add_node(EvidenceNode(
            id="risk_inaction", type=RISK, title="Cost of inaction",
            description=inaction.summary, source="cost_of_inaction"))
        g.add_edge(r_id, rec_id, SUPPORTS)
        chain.risk = r_id

    # ── material risks from the bundle ──────────────────────────────────────────────
    for i, r in enumerate(getattr(bundle, "risks", None) or []):
        if float(_g(r, "severity", 0.0) or 0.0) < 0.40:
            continue
        # never surface a legacy metric-level (volume) risk as evidence
        if _banned(f"{_g(r, 'title', '')} {_g(r, 'impact', '')}"):
            continue
        if not metric or _g(r, "metric") in (metric, None):
            r_id = g.add_node(EvidenceNode(
                id=f"risk_{i}", type=RISK, title=_g(r, "title", "Risk") or "Risk",
                description=_g(r, "impact", "") or "",
                confidence=_conf01(_g(r, "confidence", None), already01=True),
                source="risk_engine"))
            g.add_edge(r_id, rec_id, SUPPORTS)
            chain.risk = chain.risk or r_id

    # ── confidence traceability (37.5.5) ────────────────────────────────────────────
    _add_confidence(g, pkg, dec_id)

    g.chain = chain
    return g


# ── confidence sub-graph ─────────────────────────────────────────────────────────────

def _add_confidence(g: EvidenceGraph, pkg, dec_id: str) -> None:
    dc = getattr(pkg, "decision_confidence", None)
    if dc is None:
        return
    c_id = g.add_node(EvidenceNode(
        id="confidence", type=CONFIDENCE,
        title=f"Confidence {dc.score:.0f}/100 ({dc.label})",
        description="; ".join(getattr(dc, "reasons", []) or []),
        confidence=_conf01(dc.score), source="decision_confidence"))
    g.add_edge(c_id, dec_id, SUPPORTS)
    for key, label in (("forecast_confidence", "Forecast confidence"),
                       ("entity_confidence", "Entity confidence"),
                       ("risk_certainty", "Risk confidence"),
                       ("opportunity_quality", "Opportunity confidence")):
        val = getattr(dc, key, None)
        if val is None:
            continue
        s_id = g.add_node(EvidenceNode(
            id=f"conf_{key}", type=CONFIDENCE_SOURCE,
            title=f"{label}: {val:.0f}/100", confidence=_conf01(val), source="decision_confidence"))
        g.add_edge(s_id, c_id, CONTRIBUTES_TO)


# ── helpers ────────────────────────────────────────────────────────────────────────

def _forecast_node(metric, bundle) -> EvidenceNode | None:
    figures = getattr(bundle, "figures", None)
    forecasts = getattr(bundle, "forecasts", None) or {}
    fig = None
    if figures is not None and hasattr(figures, "get"):
        try:
            fig = figures.get(metric)
        except Exception:
            fig = None
    growth = _g(fig, "forecast_growth")
    if growth is None:
        return None
    horizon = _g(fig, "forecast_horizon") or 12
    fc = forecasts.get(metric) if isinstance(forecasts, dict) else None
    grain = _g(fc, "grain") or "month"
    label = _g(fc, "quality_label")
    title = (f"{metric} projected to {'grow' if growth >= 0 else 'decline'} "
             f"{abs(growth):.0f}% over {horizon} {grain}s")
    conf = _g(fc, "confidence")
    return EvidenceNode(id="forecast", type=FORECAST, title=title,
                        description=(f"{label} confidence" if label else ""),
                        confidence=_conf01(conf, already01=True), source="forecast")


_BANNED = ("depends almost entirely on volume", "reversal in volume would", "drove 100",
           "100% of the change", "relies on volume", "rests on volume",
           "build secondary", "investigate what powered")


def _banned(text: str) -> bool:
    low = (text or "").lower()
    return any(b in low for b in _BANNED)


def _conf01(val, *, already01: bool = False) -> float | None:
    if val is None:
        return None
    try:
        v = float(val)
    except (TypeError, ValueError):
        return None
    if already01:
        return max(0.0, min(1.0, v))
    return max(0.0, min(1.0, v / 100.0))


def _g(obj, name, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)
