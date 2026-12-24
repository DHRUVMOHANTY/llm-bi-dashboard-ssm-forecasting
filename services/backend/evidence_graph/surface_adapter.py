"""
Phase 37.5.8 / .9 / .10 — Evidence graph → surfaces.

Puts traceability where executives read it:
  • dashboard  — the Leadership Decision card gains an evidence count + the evidence chain;
  • memo       — a numbered, prose-free "Supporting Evidence" section;
  • deck       — a "Decision Evidence" slide IMMEDIATELY BEFORE the decision recommendation.

Plus the canonical `evidenceGraph` block (graph + traceability + challenge mode + confidence
traceability) stamped on every surface for the explain/debug output. Honest by construction: an
insufficient decision injects the "Insufficient evidence available." verdict, nothing invented.
"""
from __future__ import annotations

from .explainer import confidence_traceability, evidence_items, explain_decision
from .scoring import score_traceability


def evidence_graph_block(graph, *, pkg=None) -> dict:
    score = score_traceability(graph, pkg)
    graph.traceability_score = score.overall
    return {
        "graph": graph.to_dict(),
        "traceability": score.to_dict(),
        "challenge": explain_decision(pkg, graph) if pkg is not None else {},
        "confidenceTraceability": confidence_traceability(pkg) if pkg is not None else {},
        "evidenceItems": evidence_items(graph),
        "chain": graph.chain.to_dict(),
        "sufficient": graph.sufficient,
        "note": graph.note,
    }


def _chain_titles(graph) -> list[str]:
    return [n.title for nid in graph.chain.ordered() if (n := graph.node(nid))]


def _augment_card(card: dict, graph, block: dict) -> None:
    if not isinstance(card, dict):
        return
    card["evidenceCount"] = graph.evidence_count()
    card["evidenceChain"] = _chain_titles(graph)
    card["evidenceItems"] = block["evidenceItems"]
    card["traceabilityScore"] = block["traceability"]["overall"]
    card["confidenceTraceability"] = block["confidenceTraceability"]
    card["challenge"] = block["challenge"]


def inject_dashboard(dash: dict, graph, block: dict) -> list[str]:
    if not dash:
        return []
    dash["evidenceGraph"] = block
    _augment_card(dash.get("leadershipDecision"), graph, block)
    dl = dash.get("decisionLayer")
    if isinstance(dl, dict):
        _augment_card(dl.get("leadershipDecision"), graph, block)
    return [f"dashboard ← evidence graph ({graph.evidence_count()} signals, "
            f"traceability {block['traceability']['overall']})"]


def inject_memo(memo: dict, graph, block: dict) -> list[str]:
    if not memo:
        return []
    memo["evidenceGraph"] = block
    _augment_card((memo.get("decisionLayer") or {}).get("leadershipDecision"), graph, block)
    secs = memo.get("sections")
    if isinstance(secs, list):
        # Filter blank items BEFORE numbering, else a missing entry renders as a bare "2."
        items = [str(it).strip() for it in (block["evidenceItems"] or []) if str(it).strip()]
        if items:
            paragraphs = [f"{i}. {it}" for i, it in enumerate(items, 1)]
        else:
            paragraphs = ["Insufficient evidence available."]
        # replace an existing Supporting Evidence section or append one
        for s in secs:
            if isinstance(s, dict) and "supporting evidence" in str(s.get("title", "")).lower():
                s["paragraphs"] = paragraphs
                return ["memo 'Supporting Evidence' section upgraded"]
        secs.append({"title": "Supporting Evidence", "paragraphs": paragraphs})
        return ["memo 'Supporting Evidence' section added"]
    return ["memo ← evidence graph"]


def inject_presentation(pres: dict, graph, block: dict) -> list[str]:
    if not pres:
        return []
    pres["evidenceGraph"] = block
    _augment_card((pres.get("decisionLayer") or {}).get("leadershipDecision"), graph, block)
    slides = pres.get("slides")
    if isinstance(slides, list):
        slides[:] = [s for s in slides if not (isinstance(s, dict)
                     and s.get("id") == "slide_decision_evidence")]
        slide = _evidence_slide(graph, block)
        idx = _decision_index(slides)
        slides.insert(idx, slide)
        pres["slideCount"] = len(slides)
        return ["presentation ← decision evidence slide before decision recommendation"]
    return ["presentation ← evidence graph"]


# ── builders ──────────────────────────────────────────────────────────────────────

def _evidence_slide(graph, block: dict) -> dict:
    ct = block["confidenceTraceability"]
    return {
        "id": "slide_decision_evidence",
        "type": "decisionEvidence",
        "title": "Why We Believe This",
        "subtitle": (f"{graph.evidence_count()} supporting signals · "
                     f"traceability {block['traceability']['overall']}/100"),
        "evidenceChain": _chain_titles(graph),
        "evidenceItems": block["evidenceItems"],
        "confidenceDrivers": ct.get("sources", []) if ct.get("available") else [],
        "confidenceNote": "" if ct.get("available") else "Confidence source unavailable.",
        "sufficient": graph.sufficient,
        "note": graph.note,
        "speakerNotes": "",
    }


def _decision_index(slides: list) -> int:
    """Position immediately before the Phase 37 decision recommendation slide (37.5.10),
    else before the summary, else at the end."""
    for i, s in enumerate(slides):
        if isinstance(s, dict) and (s.get("id") == "slide_leadership_decision"
                                    or s.get("type") == "decisionRecommendation"):
            return i
    for i, s in enumerate(slides):
        if isinstance(s, dict) and (s.get("type") == "summary"
                                    or "takeaway" in str(s.get("title", "")).lower()):
            return i
    return len(slides)
