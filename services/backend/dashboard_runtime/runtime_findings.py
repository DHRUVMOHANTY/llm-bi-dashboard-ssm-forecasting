"""
Runtime findings — re-derive the analytical findings for the FILTERED view.

Constraint: no parallel analytical pipeline. This simply re-points the EXISTING
semantic reasoning at the filtered DataFrame:

    filtered df ─▶ run_semantic_parse ─▶ extract_findings ─▶ select_archetype

`run_semantic_parse` recomputes narrative signals (growth/decline/anomaly/correlation/
seasonality) on the subset, and the same `extract_findings` scorer + `select_archetype`
rules run over them. Column dtypes are fixed by the passed-in columns_metadata, so the
subset is classified consistently with generation.
"""
from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from semantic_parser.models import SemanticMetadata
from semantic_parser.parser import run_semantic_parse
from schema_assembler.narrative_planner import (
    Archetype,
    Finding,
    extract_findings,
    select_archetype,
)

logger = logging.getLogger(__name__)


def compute_runtime_findings(
    df_filtered: pd.DataFrame,
    columns_metadata: list[dict[str, Any]],
    dataset_id: str,
) -> tuple[list[Finding], Archetype, SemanticMetadata | None]:
    """Re-derive ranked findings + the story archetype for the filtered subset.

    Returns ([], steady_state, None) when the subset is too small to reason over.
    """
    # select_archetype([]) short-circuits to steady_state without touching metadata.
    if df_filtered is None or len(df_filtered) < 3:
        return [], select_archetype([], None), None  # type: ignore[arg-type]

    try:
        meta = run_semantic_parse(df_filtered, columns_metadata, dataset_id=dataset_id)
        findings = extract_findings(df_filtered, meta)
        archetype = select_archetype(findings, meta)
        return findings, archetype, meta
    except Exception as exc:
        logger.warning("Runtime findings failed: %s", exc)
        return [], select_archetype([], None), None  # type: ignore[arg-type]
