"""
Phase 44 — Memo renderer over the NarrativeGraph.

"Why should I believe this?" — evidence-heavy, claim-then-grounding, the most thorough of the
three artifacts. Where the deck is sparse and authored and the dashboard is dense and
exploratory, the memo PROVES the story: every claim is followed by the evidence it rests on.

This renderer reads ONLY the canonical NarrativeGraph (+ an optional PerspectiveLens). It never
reads a deck or dashboard surface. It emits the existing memo schema shape (sections of
{title, paragraphs[]} + summary/metrics/highlights/recommendations/outlook), so the current memo
frontend renders it with no UI change.

The perspective lens, when supplied, only re-orders which evidence LEADS and tunes the summary's
framing question — it never adds or drops a fact.
"""
from __future__ import annotations

from .models import Direction, NarrativeGraph, Polarity


def _index(graph: NarrativeGraph) -> dict:
    m = {}
    for coll in (graph.facts, graph.drivers, graph.risks, graph.opportunities,
                 graph.forecasts, graph.implications, graph.evidence):
        for n in coll:
            m[n.id] = n
    return m


def _severity(p: Polarity) -> str:
    return {Polarity.POSITIVE: "positive", Polarity.NEGATIVE: "negative",
            Polarity.NEUTRAL: "info"}[p]


def _ordered_facts(graph: NarrativeGraph, lens) -> list:
    """Facts in importance order, or in the audience's emphasis order when a lens is given."""
    if lens is None:
        return sorted(graph.facts, key=lambda f: -f.importance)
    weight = {e.ref_id: e.weight for e in lens.emphasis}
    return sorted(graph.facts, key=lambda f: -weight.get(f.id, f.importance))


def build_memo_from_graph(
    graph: NarrativeGraph,
    lens=None,
    *,
    memo_id: str,
    theme_id: str = "boardroom_light",
    accent: str | None = None,
    verbosity: str = "detailed",
) -> dict:
    """Render the graph as an evidence-heavy executive memo. Pure; the graph is never mutated."""
    idx = _index(graph)
    facts = _ordered_facts(graph, lens)

    # ── Summary — the claim, framed for the reader, with the decision up front. ──
    lead = facts[0].statement if facts else (graph.headline or f"{graph.subject} performance review.")
    decision_line = f" Recommended action: {graph.decision.headline}." if graph.decision else ""
    lens_q = f" This memo reads the evidence through a {lens.label} lens — {lens.lens_question}" if lens else ""
    summary = (graph.headline or lead) + decision_line + lens_q

    sections: list[dict] = []

    # 1. Executive Summary — headline + the 'so what'.
    exec_paras = [graph.headline or lead]
    for im in graph.implications[:2]:
        exec_paras.append(im.statement)
    if graph.decision:
        exec_paras.append(
            f"On the evidence below, the recommended action is to {graph.decision.headline.lower()}."
            + (f" {graph.decision.rationale}" if graph.decision.rationale else ""))
    sections.append({"title": "Executive Summary", "paragraphs": [p for p in exec_paras if p]})

    # 2. The Evidence — the memo's spine: each claim, then what it rests on. ──
    ev_paras: list[str] = []
    for d in graph.drivers:
        grounding = "; ".join(idx[eid].statement for eid in d.evidence_ids if eid in idx)
        line = d.statement or d.title
        if d.contribution_pct is not None:
            line += f" (contribution ≈ {abs(d.contribution_pct):.0f}%)"
        if grounding:
            line += f" — Evidence: {grounding}."
        ev_paras.append(line)
    # Facts that carry the headline, with their direction stated plainly.
    for f in facts[:4]:
        suffix = {Direction.UP: " (trending up)", Direction.DOWN: " (trending down)"}.get(f.direction, "")
        ev_paras.append(f.statement + suffix)
    if ev_paras:
        sections.append({"title": "The Evidence", "paragraphs": ev_paras})

    # 3. Risks — what could break the thesis (the memo states downside honestly). ──
    if graph.risks:
        risk_paras = []
        for r in graph.risks:
            grounding = "; ".join(idx[eid].statement for eid in r.evidence_ids if eid in idx)
            line = f"{r.title}: {r.statement}" if r.title and r.title not in r.statement else r.statement
            line += f" [severity: {r.severity}]"
            if grounding:
                line += f" Evidence: {grounding}."
            risk_paras.append(line)
        sections.append({"title": "Emerging Risks", "paragraphs": risk_paras})

    # 4. Opportunities. ──
    if graph.opportunities:
        sections.append({"title": "Growth Opportunities",
                         "paragraphs": [o.statement for o in graph.opportunities]})

    # 5. Forecast Outlook. ──
    outlook = None
    if graph.forecasts:
        f0 = graph.forecasts[0]
        outlook = f0.statement
        sections.append({"title": "Forecast Outlook",
                         "paragraphs": [f.statement for f in graph.forecasts]})

    # 6. The Decision — recommendation + why + cost of inaction + confidence. ──
    recommendations: list[dict] = []
    if graph.decision:
        d = graph.decision
        dec_paras = [d.headline]
        if d.rationale:
            dec_paras.append(d.rationale)
        if d.cost_of_inaction:
            dec_paras.append(f"Cost of inaction: {d.cost_of_inaction}")
        dec_paras.append(f"Confidence: {round(d.confidence * 100)}%.")
        sections.append({"title": "Decision Required", "paragraphs": dec_paras})
        recommendations.append({
            "title": d.headline, "action": d.headline, "rationale": d.rationale,
            "confidence": round(d.confidence, 3),
        })

    # 7. Supporting Evidence — the raw grounding points, the memo's appendix. ──
    if graph.evidence:
        sections.append({
            "title": "Supporting Evidence",
            "paragraphs": [(f"{e.metric}: {e.statement}" if e.metric else e.statement)
                           for e in graph.evidence]})

    highlights = [{"title": f.statement, "detail": "",
                   "severity": _severity(f.polarity)} for f in facts[:4]]

    memo = {
        "memoId": memo_id,
        "type": "memo",
        "title": graph.headline or f"{graph.subject} — Executive Memo",
        "subtitle": (f"{lens.label} perspective" if lens else "Executive briefing"),
        "audience": (lens.perspective.value if lens else None),
        "archetype": graph.archetype,
        "themeId": theme_id,
        "accent": accent,
        "summary": summary,
        "metrics": [],
        "highlights": highlights,
        "recommendations": recommendations,
        "outlook": outlook,
        "sections": sections,
        "perspective": (lens.perspective.value if lens else None),
        "branding": {"companyName": graph.subject},
    }
    if lens is not None:
        memo["perspectiveLens"] = {
            "perspective": lens.perspective.value, "label": lens.label,
            "lensQuestion": lens.lens_question,
            "priorities": [d.value for d in lens.priorities],
        }
    return memo
