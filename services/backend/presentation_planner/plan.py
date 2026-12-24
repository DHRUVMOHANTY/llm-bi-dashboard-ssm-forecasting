"""
Phase 46A/B — plan_story: turn the governed NarrativeGraph + canonical Thesis into a persuasive
StoryPlan. Deterministic, rendering-free, invention-free.

The argument it builds (Rule 3 — story before layout):

    Opening (the claim)  →  Situation (the number)  →  Complication (the tension)
    →  Evidence (why believe it)  →  Comparison/Opportunity  →  Decision (the call)
    →  Actions (what next)  →  Close

Each beat carries exactly one idea (Rule 2) and the governed node ids it rests on (Rule 1). The
archetype for each beat is RESOLVED from its narrative role and the node it draws on (Rule 4) —
the same fact can become a Big Number, a Comparison, or Evidence depending on the job it does.
"""
from __future__ import annotations

import re

from narrative_graph.models import Direction, NarrativeGraph, Polarity, Thesis

from .models import Archetype, Role, StoryBeat, StoryPlan

_NUM = re.compile(r"-?\d[\d,]*\.?\d*%?|\$\d[\d,]*\.?\d*[KMB]?")


def _focus(*texts: str) -> str | None:
    """The one unmistakable number/phrase a slide is built around (Rule F). First figure found."""
    for t in texts:
        if not t:
            continue
        m = _NUM.search(t)
        if m:
            return m.group(0)
    return None


def _clean(s: str | None) -> str:
    return (s or "").strip()


def _business_context_from_adapter(adapter) -> dict | None:
    """Assemble additive, read-only business-context traceability using ONLY the Narrative Adapter's
    public interfaces (Phase 54B) — pack + domain confidence, resolved KPIs, relationships, business
    events (the authored decisions that carry a ``sourceEvent``), executive decisions, and the
    per-object lineage each carries.

    Returns ``None`` when the adapter is absent, disabled or unavailable (feature-flag OFF), so the
    StoryPlan is byte-identical to the pre-wiring path. StoryPlan consumes the adapter's public
    interfaces only (duck-typed — no hard EKL import); it never touches the context object's
    internals, changes no slide ordering, selects no beat, generates no story arc, applies no
    heuristic and calls no LLM. It only surfaces authored business context alongside the unchanged
    plan."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return None
    domain = adapter.business_domain()
    expl = adapter.explainability()
    decisions = [d.to_dict() for d in adapter.executive_decisions()]
    return {
        "source": "narrative_adapter",
        "domain": domain.to_dict() if domain else None,
        "resolvedKpis": [k.to_dict() for k in adapter.resolved_kpis()],
        "relationships": [r.to_dict() for r in adapter.relationships()],
        "businessEvents": [d for d in decisions if d.get("sourceEvent")],
        "executiveDecisions": decisions,
        "explainability": expl.to_dict() if expl else None,
        "confidence": adapter.confidence(),
    }


def plan_story(graph: NarrativeGraph, thesis: Thesis | None = None, *,
               adapter=None) -> StoryPlan:
    """Compose the persuasive arc. Returns a StoryPlan whose beats are ordered for persuasion and
    sourced entirely from `graph` / `thesis`. A thin graph yields a short, honest plan.

    ``adapter`` — an optional Phase 54B Narrative Adapter (feature-flagged; default ``None``). When
    supplied and available, its authored business context is attached to the plan as read-only
    traceability ONLY; it does NOT change slide ordering, beat selection, focal beats, archetype,
    rhythm or any wording. When omitted or disabled the plan is byte-identical to the pre-54E
    output."""
    facts = sorted(graph.facts, key=lambda f: -f.importance)
    impls = sorted(graph.implications, key=lambda i: -i.importance)
    headline = _clean(thesis.headline if thesis else None) or _clean(graph.headline)

    beats: list[StoryBeat] = []

    # ── 1. OPENING — the claim. Hero. (No number competes here; it sets the frame.) ──
    if headline:
        sit = _clean(thesis.situation.current_state) if thesis and thesis.situation else ""
        beats.append(StoryBeat(
            role=Role.OPENING, archetype=Archetype.HERO, headline=headline,
            support=tuple(s for s in (sit,) if s and s != headline),
            priority=1.0, focus=None))

    # ── 2. SITUATION — the single most load-bearing number. Big Number = one focal point (Rule F) ──
    # Prefer a CURRENT-STATE fact over a projection (a forecast belongs in the appendix, not the
    # opening number); fall back to any numeric fact if that's all there is.
    def _has_num(f) -> bool:
        return f.value is not None or bool(_NUM.search(f.statement or ""))

    def _is_projection(f) -> bool:
        return any(w in (f.statement or "").lower() for w in ("project", "forecast", "expected", "will "))

    lead_metric_fact = (
        next((f for f in facts if _has_num(f) and not _is_projection(f)), None)
        or next((f for f in facts if _has_num(f)), None))
    if lead_metric_fact is not None:
        f = lead_metric_fact
        beats.append(StoryBeat(
            role=Role.SITUATION, archetype=Archetype.BIG_NUMBER,
            headline=_clean(f.statement),
            node_ids=(f.id,), priority=0.95,
            focus=_focus(f.statement, str(f.value) if f.value is not None else "")))

    # ── 3. COMPLICATION — the tension. Risk archetype (or the top negative implication). ──
    top_risk = graph.risks[0] if graph.risks else None
    neg_impl = next((i for i in impls if i.polarity is Polarity.NEGATIVE), None)
    if top_risk is not None:
        beats.append(StoryBeat(
            role=Role.COMPLICATION, archetype=Archetype.RISK,
            headline=_clean(top_risk.title) or _clean(top_risk.statement),
            support=tuple(s for s in (_clean(top_risk.statement),) if s),
            node_ids=(top_risk.id,), priority=0.85, focus=top_risk.severity))
    elif neg_impl is not None:
        beats.append(StoryBeat(
            role=Role.COMPLICATION, archetype=Archetype.RISK,
            headline=_clean(neg_impl.statement), node_ids=(neg_impl.id,), priority=0.8))

    # ── 4. EVIDENCE — what the claim rests on. Drivers first (attributed), else grounding evidence. ──
    if graph.drivers:
        d = graph.drivers[0]
        # A driver with an attributed contribution is most persuasive AS a comparison.
        if d.contribution_pct is not None:
            beats.append(StoryBeat(
                role=Role.EVIDENCE, archetype=Archetype.COMPARISON,
                headline=_clean(d.statement) or _clean(d.title),
                node_ids=(d.id,) + tuple(d.evidence_ids), priority=0.78,
                # v2.0 Task 10 — a bare "%" chip is indistinguishable from a growth/YoY figure;
                # this is a driver's contribution share, never a period-over-period change.
                focus=f"{d.contribution_pct:.0f}% contribution"))
        else:
            beats.append(StoryBeat(
                role=Role.EVIDENCE, archetype=Archetype.EVIDENCE,
                headline=_clean(d.statement) or _clean(d.title),
                node_ids=(d.id,), priority=0.7))
    elif graph.evidence:
        ev = graph.evidence[:3]
        beats.append(StoryBeat(
            role=Role.EVIDENCE, archetype=Archetype.EVIDENCE,
            headline="The evidence behind the call",
            support=tuple(_clean(e.statement) for e in ev if _clean(e.statement)),
            node_ids=tuple(e.id for e in ev), priority=0.7))
    elif len(facts) > 1:
        # No drivers/evidence nodes — let a second governed fact corroborate the situation.
        f2 = facts[1]
        beats.append(StoryBeat(
            role=Role.EVIDENCE, archetype=Archetype.EVIDENCE,
            headline=_clean(f2.statement), node_ids=(f2.id,), priority=0.65))

    # ── 5. OPPORTUNITY — the upside worth taking. ──
    if graph.opportunities:
        o = graph.opportunities[0]
        beats.append(StoryBeat(
            role=Role.OPPORTUNITY, archetype=Archetype.OPPORTUNITY,
            headline=_clean(o.title) or _clean(o.statement),
            support=tuple(s for s in (_clean(o.statement),) if s and s != _clean(o.title)),
            node_ids=(o.id,), priority=0.6))

    # ── 6. DECISION — the call leadership must make. The deck's purpose. ──
    if graph.decision is not None:
        dec = graph.decision
        support = tuple(s for s in (_clean(dec.rationale), _clean(dec.cost_of_inaction)) if s)
        beats.append(StoryBeat(
            role=Role.DECISION, archetype=Archetype.DECISION,
            headline=_clean(dec.headline), support=support,
            priority=0.92, focus=None))
        # ── 7. ACTIONS — what happens next. Roadmap (only when the decision implies movement). ──
        if _clean(dec.cost_of_inaction):
            beats.append(StoryBeat(
                role=Role.ACTION, archetype=Archetype.ROADMAP,
                headline="What happens next",
                support=(_clean(dec.cost_of_inaction),), priority=0.55))
    elif thesis is not None and _clean(thesis.what_to_do):
        beats.append(StoryBeat(
            role=Role.DECISION, archetype=Archetype.DECISION,
            headline=_clean(thesis.what_to_do), priority=0.9))

    # ── 8. APPENDIX — supporting context, deliberately last. Forecast = a trend to manage against. ──
    if graph.forecasts:
        fc = graph.forecasts[0]
        beats.append(StoryBeat(
            role=Role.APPENDIX, archetype=Archetype.TREND,
            headline=_clean(fc.statement), node_ids=(fc.id,), priority=0.4,
            focus=_focus(fc.statement)))

    # ── 9. CLOSE — the one thing to remember (the consequence), if it adds something new. ──
    # One-new-thought: suppress if the consequence already appears anywhere (a headline OR a
    # support line) earlier in the deck — a closing slide must not echo a slide already shown.
    seen_text = {b.headline for b in beats} | {s for b in beats for s in b.support}
    consequence = _clean(thesis.business_consequence) if thesis else ""
    if consequence and consequence not in seen_text:
        beats.append(StoryBeat(
            role=Role.CLOSE, archetype=Archetype.BIG_NUMBER if _focus(consequence) else Archetype.HERO,
            headline=consequence, priority=0.5, focus=_focus(consequence)))

    beats = _rhythm(beats)
    # 54E wiring: attach adapter-sourced business context (additive; None → byte-identical). Computed
    # after the arc is fully built, so it can never influence ordering, beats, focal beats or rhythm.
    plan = StoryPlan(
        subject=graph.subject, thesis_headline=headline or None,
        archetype=graph.archetype, beats=tuple(beats),
        business_context=_business_context_from_adapter(adapter))
    # 55D wiring: attach scoped, metric-specific authored story enrichment (additive; None →
    # byte-identical). Lazy import guards against any future circular-import path. Never influences
    # the arc, beat ordering, focal beats, archetype, rhythm or any beat wording.
    if adapter is not None:
        try:
            from narrative_enrichment import enrich_story_plan as _enrich_sp  # noqa: PLC0415
            plan = _enrich_sp(plan, adapter)
        except Exception:
            pass
    return plan


def _rhythm(beats: list[StoryBeat]) -> list[StoryBeat]:
    """Phase 46E — authored rhythm: never two consecutive beats of the SAME archetype, and break a
    run of 3+ equal visual weights so the deck breathes. Order is otherwise preserved (the SCQA arc
    is sacred); this only swaps an adjacent pair when it removes a monotony without disordering the
    argument. Bookends (opening hero, close) are pinned."""
    if len(beats) < 4:
        return beats
    head = beats[:1]
    tail = beats[-1:] if beats[-1].role is Role.CLOSE else []
    middle = beats[len(head): len(beats) - len(tail)]

    out: list[StoryBeat] = []
    pending = list(middle)
    while pending:
        nxt = pending.pop(0)
        prev = out[-1] if out else (head[-1] if head else None)
        if prev is not None and nxt.archetype == prev.archetype:
            swap = next((j for j, b in enumerate(pending) if b.archetype != nxt.archetype), None)
            if swap is not None:
                out.append(pending.pop(swap))
                pending.insert(0, nxt)
                continue
        out.append(nxt)
    return head + out + tail
