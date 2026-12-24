"""Phase 71 — Duplication Decision Trace (F004/F019). Reuses
``analytics_evaluation.duplication_evaluator``'s own block extraction and similarity function
rather than re-deriving it, so the trace can never disagree with the finding it explains."""
from __future__ import annotations

from analytics_evaluation.duplication_evaluator import _blocks, _similarity, _tokens
from analytics_evaluation.models import ParsedDashboard

from .models import DecisionStep, DecisionTrace


def trace_duplication(dash: ParsedDashboard) -> DecisionTrace:
    blocks = _blocks(dash)
    steps = [DecisionStep("blocks_compared", "Text blocks compared for duplication",
                          ", ".join(name for name, _ in blocks) or "none")]
    pairs = []
    for i in range(len(blocks)):
        for j in range(i + 1, len(blocks)):
            sim = _similarity(_tokens(blocks[i][1]), _tokens(blocks[j][1]))
            if sim > 0.6:
                pairs.append((blocks[i][0], blocks[j][0], sim))
    if pairs:
        for a, b, sim in pairs:
            steps.append(DecisionStep("duplicate_pair", f"'{a}' vs '{b}'", f"{sim * 100:.0f}% similar"))
    else:
        steps.append(DecisionStep("duplicate_pair", "No near-duplicate block pair found", ""))
    return DecisionTrace(dash.dashboard_id, "duplication", tuple(steps), False)
