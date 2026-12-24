"""
Phase 44 — compose the canonical NarrativeGraph from existing governed outputs.

The platform already produces a single, reconciled, surface-agnostic decision block
(`decision_layer.engine.decision_layer_block`) plus a leadership-decision card
(`decision_intelligence`). Those are the truth — already governed by the fact gate and the
narrative authority. Phase 44 does NOT re-analyse; it re-SHAPES that truth into the canonical
graph the three renderers will consume, so no artifact has to read another artifact's surface.

`compose_from_decision_layer` is a pure mapping. It invents nothing: every node is a re-statement
of a field that already exists in the block. Empty inputs yield empty collections, never filler.
"""
from __future__ import annotations

from .models import (
    Decision, Direction, Driver, Evidence, Fact, Forecast, Implication,
    NarrativeGraph, Opportunity, Polarity, Risk, Situation, Thesis,
)

_NEG = ("declin", "down", "drop", "weaken", "erode", "risk", "loss", "fell", "stall",
        "shrink", "concentrat", "depend", "adverse", "weak")
_POS = ("grow", "growth", "increase", "rose", "gain", "expand", "accelerat", "improv",
        "strong", "record", "up ", "rising")
_FLAT = ("stable", "flat", "steady", "unchanged", "broadly", "plateau")


def _polarity(text: str, hint: str | None = None) -> Polarity:
    if hint in ("positive", "negative", "neutral"):
        return {"positive": Polarity.POSITIVE, "negative": Polarity.NEGATIVE,
                "neutral": Polarity.NEUTRAL}[hint]
    t = (text or "").lower()
    if any(k in t for k in _FLAT):
        return Polarity.NEUTRAL
    if any(k in t for k in _NEG):
        return Polarity.NEGATIVE
    if any(k in t for k in _POS):
        return Polarity.POSITIVE
    return Polarity.NEUTRAL


def _direction(text: str, hint: str | None = None) -> Direction:
    if hint == "positive":
        return Direction.UP
    if hint == "negative":
        return Direction.DOWN
    t = (text or "").lower()
    if any(k in t for k in _FLAT):
        return Direction.FLAT
    if any(k in t for k in _NEG):
        return Direction.DOWN
    if any(k in t for k in _POS):
        return Direction.UP
    return Direction.FLAT


def _conf01(v) -> float:
    """Normalise a confidence to 0..1 (the leadership card stores 0..100)."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return 0.6
    return round(f / 100.0, 3) if f > 1.0 else round(f, 3)


def compose_from_decision_layer(
    block: dict | None,
    *,
    subject: str,
    leadership: dict | None = None,
    headline: str | None = None,
    archetype: str | None = None,
) -> NarrativeGraph:
    """Map the governed decision block (+ leadership card) into the canonical graph."""
    block = block or {}
    briefing = block.get("briefing") or {}
    takeaways: list[str] = [t for t in (briefing.get("keyTakeaways") or []) if t and t.strip()]
    brief_conf = float(briefing.get("confidence") or 0.6)

    # ── Facts — the briefing's factual takeaways (the "Recommended:" line is the decision,
    #    not a fact, so it is excluded here and routed to Decision below).
    facts: list[Fact] = []
    implications: list[Implication] = []
    for i, t in enumerate(takeaways):
        if t.lower().startswith("recommended"):
            continue
        pol = _polarity(t)
        facts.append(Fact(
            id=f"fact_{i}", statement=t, polarity=pol, direction=_direction(t),
            importance=round(max(0.4, 1.0 - i * 0.12), 3), confidence=brief_conf,
        ))
        # The interpretive takeaways (stall / weakening / standing still) are also the
        # "so what" — surface them as implications so the deck/memo can lead with meaning.
        if pol is not Polarity.NEUTRAL and any(
            k in t.lower() for k in ("stall", "weaken", "erode", "rely", "rests", "no second", "standing still")
        ):
            implications.append(Implication(
                id=f"impl_{i}", statement=t, polarity=pol,
                importance=round(max(0.4, 1.0 - i * 0.12), 3), fact_ids=(f"fact_{i}",)))

    evidence: list[Evidence] = []

    # ── Drivers ──
    drivers: list[Driver] = []
    for i, d in enumerate(block.get("drivers") or []):
        if not (d.get("title") or d.get("evidence")):
            continue
        ev_id = f"ev_d{i}"
        if d.get("evidence"):
            evidence.append(Evidence(id=ev_id, statement=d["evidence"], metric=d.get("metric")))
        drivers.append(Driver(
            id=f"driver_{i}", title=d.get("title") or "Driver",
            statement=d.get("evidence") or d.get("title") or "",
            contribution_pct=d.get("contributionPct"),
            direction=_direction("", d.get("direction")),
            confidence=float(d.get("confidence") or 0.6),
            evidence_ids=(ev_id,) if d.get("evidence") else (),
        ))

    # ── Risks ──
    risks: list[Risk] = []
    for i, r in enumerate(block.get("risks") or []):
        if not (r.get("title") or r.get("impact")):
            continue
        ev_ids = []
        for j, e in enumerate(r.get("evidence") or []):
            eid = f"ev_r{i}_{j}"
            evidence.append(Evidence(id=eid, statement=str(e)))
            ev_ids.append(eid)
        sev = (r.get("severityLabel") or "moderate").lower()
        risks.append(Risk(
            id=f"risk_{i}", title=r.get("title") or "Risk",
            statement=r.get("impact") or r.get("title") or "",
            severity=sev if sev in ("high", "moderate", "low") else "moderate",
            timeframe=r.get("timeframe") or None,
            confidence=float(r.get("confidence") or 0.6),
            evidence_ids=tuple(ev_ids),
        ))

    # ── Forecast ──
    forecasts: list[Forecast] = []
    fo = block.get("forecastOutlook")
    if fo and fo.get("statement"):
        g = fo.get("growthPct")
        forecasts.append(Forecast(
            id="forecast_0", metric=fo.get("metric") or subject, statement=fo["statement"],
            horizon=(f"{fo.get('horizon')} months" if fo.get("horizon") else None),
            direction=Direction.UP if (g or 0) >= 0 else Direction.DOWN,
            projected_change_pct=g, confidence=float(fo.get("confidence") or 0.5),
            quality=(fo.get("confidenceLabel") or "moderate"),
        ))

    # ── Opportunities + Decision from the leadership card; fall back to top recommendation ──
    opportunities: list[Opportunity] = []
    decision: Decision | None = None
    if leadership:
        for i, o in enumerate(leadership.get("opportunities") or []):
            label = o.get("title") or o.get("dimensionValue") or o.get("name")
            stmt = o.get("rationale") or o.get("description") or label
            if not stmt:
                continue
            opportunities.append(Opportunity(
                id=f"opp_{i}", title=label or "Opportunity", statement=stmt,
                potential=o.get("potentialLabel") or o.get("impact") or None,
                confidence=_conf01(o.get("confidence")),
            ))
        action = leadership.get("recommendedAction")
        if action:
            decision = Decision(
                headline=action, rationale=leadership.get("why") or "", archetype=archetype,
                confidence=_conf01(leadership.get("confidence")),
                cost_of_inaction=leadership.get("costOfInaction") or None,
            )
    if decision is None:
        recs = block.get("recommendations") or []
        if recs:
            r0 = recs[0]
            decision = Decision(
                headline=r0.get("action") or r0.get("title") or "Act on the analysis",
                rationale=r0.get("rationale") or "", archetype=archetype,
                confidence=float(r0.get("confidence") or 0.5),
            )

    return NarrativeGraph(
        subject=subject,
        facts=tuple(facts), drivers=tuple(drivers), risks=tuple(risks),
        opportunities=tuple(opportunities), forecasts=tuple(forecasts),
        implications=tuple(implications), evidence=tuple(evidence), decision=decision,
        headline=headline, archetype=archetype,
    )


# ── Compose from legacy planner Findings ──────────────────────────────────────────
# The one-shot Studio path (`/api/studio/generate`) builds a deck from the legacy
# narrative_planner (extract_findings → select_archetype), NOT the semantic decision
# block. Those Findings are structured intelligence in their own right, so we can compose
# a graph from them directly — never from the rendered deck. Same principle as above: no
# node is invented; every node re-states a Finding the planner already scored.

def _severity_polarity(sev: str) -> Polarity:
    return {"positive": Polarity.POSITIVE, "negative": Polarity.NEGATIVE,
            "warning": Polarity.NEGATIVE, "info": Polarity.NEUTRAL}.get(sev, Polarity.NEUTRAL)


def compose_from_findings(
    findings,
    *,
    subject: str,
    archetype: str | None = None,
    headline: str | None = None,
) -> NarrativeGraph:
    """Map a list of legacy `Finding`s into the canonical graph (facts/risks/opportunities).

    A Finding carries: kind, column, title, detail, severity, score, magnitude_pct. We keep
    the mapping honest — a negative/warning finding also surfaces as a Risk; a strong positive
    finding also surfaces as an Opportunity; the interpretive lead becomes an Implication."""
    facts: list[Fact] = []
    risks: list[Risk] = []
    opportunities: list[Opportunity] = []
    implications: list[Implication] = []

    ranked = sorted(findings or [], key=lambda f: -float(getattr(f, "score", 0) or 0))
    for i, f in enumerate(ranked):
        sev = (getattr(f, "severity", "") or "").lower()
        pol = _severity_polarity(sev)
        stmt = (getattr(f, "detail", None) or getattr(f, "title", None) or "").strip()
        if not stmt:
            continue
        importance = round(max(0.3, min(1.0, float(getattr(f, "score", 0) or 0) / 100.0)), 3)
        mag = getattr(f, "magnitude_pct", None)
        fid = f"fact_{i}"
        facts.append(Fact(
            id=fid, statement=stmt, polarity=pol,
            direction=_direction(stmt, "positive" if pol is Polarity.POSITIVE
                                  else "negative" if pol is Polarity.NEGATIVE else None),
            importance=importance, confidence=0.6, metric=getattr(f, "column", None) or None,
        ))
        if sev in ("negative", "warning"):
            risks.append(Risk(
                id=f"risk_{i}", title=getattr(f, "title", None) or "Risk", statement=stmt,
                severity="high" if (mag is not None and abs(mag) >= 20) else "moderate",
                confidence=0.6))
        elif pol is Polarity.POSITIVE and importance >= 0.4:
            opportunities.append(Opportunity(
                id=f"opp_{i}", title=getattr(f, "title", None) or "Opportunity",
                statement=stmt, confidence=round(importance, 3)))
        # The top interpretive finding is also the 'so what' — surface it as an implication.
        if i == 0 and pol is not Polarity.NEUTRAL:
            implications.append(Implication(
                id="impl_0", statement=stmt, polarity=pol, importance=importance,
                fact_ids=(fid,)))

    return NarrativeGraph(
        subject=subject,
        facts=tuple(facts), drivers=(), risks=tuple(risks),
        opportunities=tuple(opportunities), forecasts=(), implications=tuple(implications),
        evidence=(), decision=None, headline=headline, archetype=archetype,
    )


# ── Phase 45 — compose the executive THESIS from the governed graph ──────────────────────
# The thesis is the single narrative spine every artifact opens on. It is DERIVED, never invented:
# every part restates a node already in the graph (which itself only restated a governed field).
# Rule 1 is enforced — a thesis is only produced when at least one governed fact/implication backs
# it. Returns None for an empty graph (no filler thesis).

# Vanity/technical metrics the governance gate scrubs from executive surfaces — the thesis must
# not LEAD with them (it would be blanked at the gate). Kept narrow: real counts like "Customer
# Count" stay; only the structural row-count and machine units are excluded.
_VANITY_TOKENS = ("record count", "milliseconds", "millisecond", "uuid", "guid", " surrogate")


# archetype → the plain-language trend the situation is in.
_ARCHETYPE_TREND = {
    "growth_story": "growing", "growth_concentration": "growing",
    "risk_alert": "declining", "decline": "declining", "strategic_decline": "declining",
    "turnaround": "volatile", "opportunity": "growing",
    "steady_state": "stable", "strategic_stagnation": "stable", "stasis": "stable",
}


def _trend_from(graph: NarrativeGraph) -> str:
    if graph.archetype and graph.archetype in _ARCHETYPE_TREND:
        return _ARCHETYPE_TREND[graph.archetype]
    # else majority direction of the load-bearing facts
    ups = sum(1 for f in graph.facts if f.direction is Direction.UP)
    downs = sum(1 for f in graph.facts if f.direction is Direction.DOWN)
    if ups > downs:
        return "growing"
    if downs > ups:
        return "declining"
    return "stable"


def compose_thesis(graph: NarrativeGraph) -> Thesis | None:
    """Derive the canonical executive thesis from the governed graph. Deterministic; no node is
    invented. None when the graph has no facts AND no headline (nothing to stand on).

    There is ONE narration style. The three artifacts (dashboard / memo / presentation) differ by
    their structural role-framing — what is happening / why it matters / what to do — NOT by an
    audience persona. (Phase 45B persona reframing was removed by design.)"""
    facts_by_imp = sorted(graph.facts, key=lambda f: -f.importance)
    impls_by_imp = sorted(graph.implications, key=lambda i: -i.importance)

    headline = (graph.headline
                or (impls_by_imp[0].statement if impls_by_imp else None)
                or (facts_by_imp[0].statement if facts_by_imp else None))
    if not headline or (not graph.facts and not graph.headline):
        return None  # Rule 1: a thesis must rest on at least one governed finding.

    def _clean(s) -> str:
        return (s or "").strip()

    # A statement is "business clean" if it isn't dominated by a vanity/technical metric the
    # governance gate scrubs from executive surfaces (Record Count, Milliseconds, surrogate keys).
    # Leading the thesis with such text gets it blanked by the gate; the governed headline is always
    # clean, so we fall back to it. This keeps the thesis gate-survivable AND executive-grade.
    def _bizclean(s) -> bool:
        t = _clean(s).lower()
        return bool(t) and not any(v in t for v in _VANITY_TOKENS)

    # Situation — the load-bearing STATE of the business. Prefer a CLEAN neutral state fact; fall
    # back to any clean fact, then the (gate-clean) headline — never empty, never vanity-led.
    neutral_clean = [f for f in facts_by_imp if f.polarity is Polarity.NEUTRAL and _bizclean(f.statement)]
    any_clean = [f for f in facts_by_imp if _bizclean(f.statement)]
    current = (_clean(neutral_clean[0].statement) if neutral_clean
               else _clean(any_clean[0].statement) if any_clean else "") or headline
    trend = _trend_from(graph)
    sit_conf = round(sum(f.confidence for f in graph.facts) / len(graph.facts), 3) \
        if graph.facts else 0.6
    situation = Situation(current_state=current, trend_state=trend, confidence=sit_conf)

    # Supporting points — the next CLEAN governed facts (skip the one already used as the situation).
    used = {current, headline}
    supporting = tuple(_clean(f.statement) for f in facts_by_imp
                       if _bizclean(f.statement) and _clean(f.statement) not in used)[:3]

    # Business consequence — the 'so what': top clean implication, else a clean negative fact, else
    # the decision's cost of inaction, else the forecast outlook. Never fabricated, never vanity-led.
    impl_clean = [i for i in impls_by_imp if _bizclean(i.statement)]
    neg_clean = [f for f in facts_by_imp if f.polarity is Polarity.NEGATIVE and _bizclean(f.statement)]
    consequence = (
        (_clean(impl_clean[0].statement) if impl_clean else "")
        or (_clean(neg_clean[0].statement) if neg_clean else "")
        or (_clean(graph.decision.cost_of_inaction) if graph.decision and _bizclean(graph.decision.cost_of_inaction) else "")
        or (_clean(graph.forecasts[0].statement) if graph.forecasts and _bizclean(graph.forecasts[0].statement) else "")
        or None)

    # Confidence — the decision's (the act-on-it confidence) if present, else the situation's.
    confidence = graph.decision.confidence if graph.decision else sit_conf

    # Role-framings — same thesis, three lead questions (Artifact Roles). Each is guaranteed
    # non-empty by falling back to the headline (the one claim every surface shares).
    what_is_happening = current or headline                         # dashboard — state/numbers
    why_it_matters = consequence or current or headline             # memo — interpretation
    what_to_do = (_clean(graph.decision.headline) if graph.decision else "") \
        or (_clean(graph.opportunities[0].statement) if graph.opportunities else "") \
        or (f"Confront: {_clean(graph.risks[0].title)}" if graph.risks else "") \
        or None                                                     # presentation — action

    thesis = Thesis(
        headline=headline, situation=situation, supporting_points=supporting,
        business_consequence=consequence, confidence=round(confidence, 3),
        what_is_happening=what_is_happening, why_it_matters=why_it_matters, what_to_do=what_to_do,
    )
    return thesis
