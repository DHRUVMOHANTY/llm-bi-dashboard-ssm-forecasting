"""
Derived metrics (FUTURE) — runtime-computed measures from the filtered subset.

Seam for metrics that only make sense relative to the active selection, e.g.
"selected segment as % of total", contribution-to-change, or share-of-filtered.
Defined here so the runtime package has a stable home for them; not yet wired.
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from semantic_parser.models import SemanticMetadata


def compute_derived_metrics(
    df_filtered: pd.DataFrame,
    df_full: pd.DataFrame,
    metadata: SemanticMetadata,
) -> dict[str, Any]:
    """Placeholder. Returns no derived metrics until this feature is built."""
    return {}
