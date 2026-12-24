"""
Narrative runtime — orchestrates the live analytical cognition for a filtered view.

Ties the runtime modules together into one deterministic pass:

    filtered df ─▶ runtime_findings ─▶ {insights, recommendations, summary}

Everything funnels through the EXISTING semantic reasoning (run_semantic_parse →
extract_findings → select_archetype) and the EXISTING cognition profile + recommendation
templates. No LLM on the interaction path; no parallel analytical pipeline.
"""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from schema_assembler.cognition import CognitionProfile
from schema_assembler.narrative_planner import _ARCHETYPES
from dashboard_runtime.runtime_findings import compute_runtime_findings
from dashboard_runtime.runtime_insights import build_runtime_insights
from dashboard_runtime.runtime_recommendations import build_runtime_recommendations
from dashboard_runtime.runtime_summary import build_runtime_summary

logger = logging.getLogger(__name__)


def recompute_narrative(
    df_filtered: pd.DataFrame,
    columns_metadata: list[dict[str, Any]],
    dataset_id: str,
    profile: CognitionProfile,
    industry: str,
    total_rows: int,
    archetype_override: str | None = None,
) -> dict[str, Any]:
    """Return the live narrative block for the filtered selection.

    Shape: { archetype, summary, insights:[...], recommendations:[...], rowCount }.
    `archetype_override` (a conversational "tell it as a risk story" intent) forces the
    narrative frame; the findings still drive the actual content. Always returns a valid
    block — degrades to an empty/steady narrative on any error.
    """
    row_count = int(len(df_filtered)) if df_filtered is not None else 0
    try:
        findings, archetype, meta = compute_runtime_findings(
            df_filtered, columns_metadata, dataset_id
        )
        if archetype_override and archetype_override in _ARCHETYPES:
            archetype = _ARCHETYPES[archetype_override]
        # Cognition mode shapes narrative depth (visible even on the full dataset):
        # minimal = punchy + 1 action; detailed = layered summary + 3 actions.
        rec_count = {"minimal": 1, "medium": 2, "detailed": 3}.get(profile.level, 2)
        sup_count = {"minimal": 0, "medium": 2, "detailed": 3}.get(profile.level, 2)
        return {
            "archetype": archetype.id,
            "archetypeLabel": archetype.hero_kicker,
            "summary": build_runtime_summary(findings, archetype, row_count, total_rows, sup_count),
            "insights": build_runtime_insights(findings, profile),
            "recommendations": build_runtime_recommendations(meta, industry, count=rec_count),
            "rowCount": row_count,
        }
    except Exception as exc:
        logger.warning("Narrative runtime failed: %s", exc)
        return {
            "archetype": "steady_state",
            "archetypeLabel": "Performance Review",
            "summary": "",
            "insights": [],
            "recommendations": [],
            "rowCount": row_count,
        }
