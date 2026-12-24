"""
Detects categorical dimension columns suitable for groupBy, filters, and breakdowns.
"""

from __future__ import annotations
import re
from typing import Any

import pandas as pd

from semantic_parser.models import DimensionColumn

_GEO_KW = {
    "region", "city", "country", "state", "province", "territory",
    "district", "zone", "area", "location", "market", "geography", "geo",
    "branch", "outlet", "store",
}

_DIMENSION_KW = _GEO_KW | {
    "category", "segment", "channel", "type", "class", "group",
    "product", "brand", "sku", "department", "division", "team",
    "status", "stage", "tier", "level", "priority", "source",
    "platform", "device", "gender", "age_group", "industry",
    "supplier", "vendor", "partner", "client",
}

_EXCLUDE_KW = {"id", "key", "code", "index", "uuid", "hash", "token"}


def _normalise(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "_", name.lower())


def _keyword_score(norm: str) -> tuple[float, str | None]:
    parts = set(re.split(r"[_\s\-]+", norm))
    if parts & _EXCLUDE_KW:
        return 0.0, None
    for kw in sorted(_DIMENSION_KW, key=len, reverse=True):
        if kw in norm:
            return 1.0, kw
    return 0.0, None


def _cardinality_class(n: int) -> str:
    if n <= 8:
        return "low"
    if n <= 30:
        return "medium"
    return "high"


def detect_dimensions(
    df: pd.DataFrame,
    columns_metadata: list[dict[str, Any]],
) -> list[DimensionColumn]:
    categorical_cols = [c["name"] for c in columns_metadata if c.get("dtype") == "categorical"]
    dimensions: list[DimensionColumn] = []

    for col in categorical_cols:
        if col not in df.columns:
            continue
        series = df[col].dropna().astype(str)
        if len(series) == 0:
            continue

        norm = _normalise(col)
        kw_score, matched_kw = _keyword_score(norm)
        cardinality = int(series.nunique())
        card_class = _cardinality_class(cardinality)

        # Boost confidence for low-cardinality columns even without keyword match
        # (e.g. a column with 4 unique values is almost certainly a dimension)
        cardinality_bonus = 0.3 if cardinality <= 8 else (0.1 if cardinality <= 30 else 0.0)
        confidence = round(min(kw_score * 0.7 + cardinality_bonus, 1.0), 3)

        is_geo = any(kw in norm for kw in _GEO_KW)
        is_filter_candidate = cardinality <= 50  # multiselect/dropdown impractical beyond ~50

        top_values = (
            series.value_counts().head(5).index.tolist()
        )

        dimensions.append(
            DimensionColumn(
                column=col,
                confidence=confidence,
                cardinality=cardinality,
                cardinality_class=card_class,
                is_geographic=is_geo,
                is_categorical_filter=is_filter_candidate,
                keyword_match=matched_kw,
                top_values=[str(v) for v in top_values],
            )
        )

    # Sort: highest confidence first
    dimensions.sort(key=lambda d: d.confidence, reverse=True)
    return dimensions
