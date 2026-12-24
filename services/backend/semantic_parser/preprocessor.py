"""
DataFrame preprocessing pipeline — runs before semantic parse.

Normalizations applied in order:
  1. Strip timezone from already-parsed datetime columns
  2. Re-classify categorical columns that actually contain dates
  3. Sample oversized DataFrames (>500K rows) with temporal awareness

Entry point: preprocess_dataframe(df, columns_metadata) → (df, columns_metadata)
Utility:     safe_column_slug(name) → CSS/JSON-safe slug string
"""
from __future__ import annotations

import logging
import re
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

_MAX_ROWS = 500_000
_TEMPORAL_THRESHOLD = 0.5  # fraction of sample rows that must parse as dates

# Common non-standard date formats not auto-detected by pandas
_FALLBACK_DATE_FORMATS = [
    "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d",
    "%b-%y", "%b %Y", "%B %Y", "%Y-%m",
]


def safe_column_slug(name: str) -> str:
    """
    Convert any column name to a safe identifier for widget IDs, CSS classes,
    and JSON keys.  Strips everything except [a-z0-9_]; never returns empty.

    Examples:
      "Revenue ($)"  → "revenue_"
      "% Change"     → "_change"
      "Q1/Q2 Sales"  → "q1_q2_sales"
      "2024_total"   → "col_2024_total"  (leading digit prefixed)
    """
    slug = re.sub(r"[^a-z0-9_]", "", name.lower().replace(" ", "_").replace("-", "_"))
    if not slug:
        return "col"
    if slug[0].isdigit():
        slug = "col_" + slug
    return slug


def _strip_tz(series: pd.Series) -> pd.Series:
    """Return a timezone-naive copy of a datetime series.  No-op if already naive."""
    if pd.api.types.is_datetime64_any_dtype(series) and series.dt.tz is not None:
        return series.dt.tz_localize(None)
    return series


def _try_parse_temporal(series: pd.Series) -> pd.Series | None:
    """
    Try to parse an object/string series as dates.
    Tries standard pandas parsing, then a list of fallback format strings.
    Returns a timezone-naive datetime Series if ≥50% of non-null values parse,
    otherwise returns None.
    """
    sample = series.dropna().head(50)
    if len(sample) == 0:
        return None

    parsed = pd.to_datetime(sample, errors="coerce")
    best_rate = parsed.notna().sum() / len(sample)

    if best_rate < _TEMPORAL_THRESHOLD:
        for fmt in _FALLBACK_DATE_FORMATS:
            try:
                alt = pd.to_datetime(sample, format=fmt, errors="coerce")
                alt_rate = alt.notna().sum() / len(sample)
                if alt_rate > best_rate:
                    best_rate = alt_rate
            except Exception:
                continue

    if best_rate < _TEMPORAL_THRESHOLD:
        return None

    full = pd.to_datetime(series, errors="coerce")
    return _strip_tz(full)


def _sample(df: pd.DataFrame, date_col: str | None) -> pd.DataFrame:
    """
    Reduce an oversized DataFrame to _MAX_ROWS rows.
    For temporal data: evenly-spaced rows preserve the time distribution.
    For non-temporal: random sample with a fixed seed for reproducibility.
    """
    if len(df) <= _MAX_ROWS:
        return df

    logger.warning(
        "Large dataset (%d rows) — sampling down to %d rows",
        len(df), _MAX_ROWS,
    )
    if date_col and date_col in df.columns:
        step = max(1, len(df) // _MAX_ROWS)
        return df.iloc[::step].reset_index(drop=True)

    return df.sample(_MAX_ROWS, random_state=42).reset_index(drop=True)


def preprocess_dataframe(
    df: pd.DataFrame,
    columns_metadata: list[dict[str, Any]],
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """
    Normalize a raw DataFrame before semantic parsing.

    Always returns a valid (df, columns_metadata) pair.
    df is a copy — the original is not modified.
    columns_metadata dtype fields may be updated in-place.
    """
    df = df.copy()

    # 1. Strip timezone from any already-detected datetime columns
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            if df[col].dt.tz is not None:
                df[col] = df[col].dt.tz_localize(None)
                logger.debug("Stripped timezone from column %r", col)

    # 2. Re-examine categorical columns for hidden date content
    for meta in columns_metadata:
        col = meta.get("name", "")
        if meta.get("dtype") != "categorical" or col not in df.columns:
            continue
        parsed = _try_parse_temporal(df[col])
        if parsed is not None:
            df[col] = parsed
            meta["dtype"] = "temporal"
            logger.debug("Reclassified column %r as temporal", col)

    # 3. Sample if oversized
    date_col = next(
        (c["name"] for c in columns_metadata if c.get("dtype") == "temporal"),
        None,
    )
    df = _sample(df, date_col)

    return df, columns_metadata
