"""
Runtime recommendations — adapt strategic recommendations to the filtered context.

Reuses the EXACT recommendation templates + signal-picking logic from the presentation
builder, run against the filtered subset's narrative signals. No parallel template set.
"""
from __future__ import annotations

from typing import Any

from semantic_parser.models import SemanticMetadata
from schema_assembler.presentation_builder import _build_rec_from_signal, _pick_rec_signal


def build_runtime_recommendations(
    metadata: SemanticMetadata | None,
    industry: str,
    count: int = 3,
) -> list[dict[str, Any]]:
    """Recommendation cards derived from the filtered subset's signals."""
    if metadata is None or not getattr(metadata, "narrative_signals", None):
        return []

    recs: list[dict[str, Any]] = []
    for j in range(count):
        signal = _pick_rec_signal(metadata.narrative_signals, j)
        if signal is None:
            continue
        title, desc = _build_rec_from_signal(signal, j, industry)
        recs.append({
            "title": title,
            "description": desc,
            "priority": "high" if j == 0 else "medium",
        })
    return recs
