"""
Runtime summary — a deterministic executive summary of the filtered view.

Built from the top filtered findings + the selected archetype's framing. Reuses the
archetype voice (hero_kicker / frame) so the live summary speaks in the same register
as the generated deck. No LLM on the interaction path.
"""
from __future__ import annotations

from schema_assembler.narrative_planner import Archetype, Finding


def build_runtime_summary(
    findings: list[Finding],
    archetype: Archetype,
    row_count: int,
    total_rows: int,
    supporting_count: int = 2,
) -> str:
    """Executive summary for the current selection.

    `supporting_count` (driven by the cognition mode) controls how many secondary
    signals the summary names — minimal stays punchy, detailed goes deeper.
    """
    scope = ""
    if total_rows and row_count and row_count < total_rows:
        pct = round(100.0 * row_count / total_rows)
        scope = f"Across the selected {pct}% of records ({row_count:,} rows), "
    elif row_count:
        scope = f"Across {row_count:,} records, "

    if not findings:
        return (
            f"{scope}no standout signals emerge — the selection looks steady."
            if scope else "No standout signals in the current selection."
        ).capitalize()

    top = findings[0]
    lead = top.detail.rstrip(".")
    supporting = [f.title for f in findings[1:1 + max(0, supporting_count)]]
    tail = f" Watch also: {', '.join(supporting)}." if supporting else ""

    # archetype.frame is a clause like "Momentum is the headline".
    frame = archetype.frame.rstrip(".")
    return f"{scope}{frame.lower() if scope else frame}. {lead}.{tail}"
