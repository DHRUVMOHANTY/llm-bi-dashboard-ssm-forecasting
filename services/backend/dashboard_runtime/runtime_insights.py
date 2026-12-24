"""
Runtime insights — turn filtered findings into ranked insight cards.

Reuses the findings' own ranking (extract_findings already sorted by score) and the
cognition profile's `insight_count` (granularity). No new scoring logic.
"""
from __future__ import annotations

from typing import Any

from schema_assembler.cognition import CognitionProfile
from schema_assembler.narrative_planner import Finding


def build_runtime_insights(
    findings: list[Finding],
    profile: CognitionProfile,
) -> list[dict[str, Any]]:
    """Top-N findings (N from the cognition profile) as insight-card dicts.

    Shape matches the dashboard insight widget so the frontend can drop them in:
    { text, severity, source, tags }.
    """
    items: list[dict[str, Any]] = []
    for f in findings[: profile.insight_count]:
        items.append({
            "text": f.detail,
            "severity": f.severity,
            "source": f.column,
            "tags": [f.kind] + ([f.signal_type] if f.signal_type else []),
            "title": f.title,
        })
    return items
