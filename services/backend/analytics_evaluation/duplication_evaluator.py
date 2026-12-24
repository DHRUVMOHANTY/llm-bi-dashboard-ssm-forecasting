"""
Phase 70, Step 7 — Duplication.

Measures textual duplication across a dashboard's headline / executive summary / drivers / risks /
recommendations, two ways: EXACT repeated sentences (F019 — the mission's own "same evidence,
different placement" case) and near-duplicate blocks via token-Jaccard similarity (F004 — the
"same evidence, different wording" case), matching the same deterministic approach
``executive_business_reasoning.insight_quality`` already established for a different surface.
"""
from __future__ import annotations

import re

from .models import Finding, ParsedDashboard

_SIMILARITY_THRESHOLD = 0.6
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> set[str]:
    return set(_TOKEN_RE.findall((text or "").lower()))


def _similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def _blocks(dash: ParsedDashboard) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if dash.headline:
        out.append(("headline", dash.headline))
    if dash.executive_summary:
        out.append(("summary", dash.executive_summary))
    for d in dash.drivers:
        out.append((f"driver:{d.title}", d.evidence or d.title))
    for r in dash.risks:
        out.append((f"risk:{r.title}", " ".join(r.evidence) or r.title))
    for r in dash.recommendations:
        out.append((f"recommendation:{r.title}", r.rationale or r.action or r.title))
    return [(name, text) for name, text in out if text]


def evaluate_duplication(dash: ParsedDashboard) -> tuple[float, list[Finding]]:
    """(repetition_pct, findings) — 0.0 when there's fewer than 2 text blocks to compare (honest
    n/a-as-zero, since there's structurally nothing that could repeat)."""
    blocks = _blocks(dash)
    findings: list[Finding] = []
    if len(blocks) < 2:
        return 0.0, findings

    seen_exact: set[str] = set()
    for name, text in blocks:
        norm = text.strip().lower()
        if norm in seen_exact:
            findings.append(Finding("F019", "medium", dash.dashboard_id,
                                     f"'{name}' repeats a sentence verbatim already used elsewhere "
                                     f"in this dashboard."))
        else:
            seen_exact.add(norm)

    total_pairs = 0
    dup_pairs = 0
    for i in range(len(blocks)):
        for j in range(i + 1, len(blocks)):
            total_pairs += 1
            sim = _similarity(_tokens(blocks[i][1]), _tokens(blocks[j][1]))
            if sim > _SIMILARITY_THRESHOLD:
                dup_pairs += 1
                findings.append(Finding(
                    "F004", "medium", dash.dashboard_id,
                    f"'{blocks[i][0]}' and '{blocks[j][0]}' are {sim * 100:.0f}% textually similar "
                    f"— duplicated reasoning, not independent evidence."))

    repetition_pct = 100.0 * dup_pairs / total_pairs if total_pairs else 0.0
    return repetition_pct, findings
