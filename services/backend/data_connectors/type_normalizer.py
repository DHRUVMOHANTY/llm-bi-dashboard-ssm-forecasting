"""
Deterministic type normalization — collapses every dialect's native type and
every pandas dtype into the stable :class:`NormalizedType` vocabulary.

Kept in one place so SQL and file connectors agree on the mapping; the
discovery engine then never has to special-case a backend.
"""

from __future__ import annotations

import re

import pandas as pd

from .models import NormalizedType

# Ordered (substring, type) rules matched against an UPPER-cased SQL type name.
# First match wins, so more specific tokens precede broader ones.
_SQL_TYPE_RULES: list[tuple[str, NormalizedType]] = [
    ("TIMESTAMP", NormalizedType.DATETIME),
    ("DATETIME", NormalizedType.DATETIME),
    ("DATE", NormalizedType.DATE),
    ("TIME", NormalizedType.TIME),
    ("BOOL", NormalizedType.BOOLEAN),
    ("BIT", NormalizedType.BOOLEAN),
    ("SERIAL", NormalizedType.INTEGER),
    ("INT", NormalizedType.INTEGER),     # INT, INTEGER, BIGINT, SMALLINT, TINYINT
    ("DECIMAL", NormalizedType.FLOAT),
    ("NUMERIC", NormalizedType.FLOAT),
    ("NUMBER", NormalizedType.FLOAT),    # Snowflake/Oracle NUMBER
    ("REAL", NormalizedType.FLOAT),
    ("FLOAT", NormalizedType.FLOAT),
    ("DOUBLE", NormalizedType.FLOAT),
    ("MONEY", NormalizedType.FLOAT),
    ("JSON", NormalizedType.JSON),
    ("JSONB", NormalizedType.JSON),
    ("BLOB", NormalizedType.BINARY),
    ("BYTEA", NormalizedType.BINARY),
    ("BINARY", NormalizedType.BINARY),
    ("UUID", NormalizedType.STRING),
    ("CHAR", NormalizedType.STRING),     # CHAR, VARCHAR, NCHAR …
    ("TEXT", NormalizedType.STRING),
    ("STRING", NormalizedType.STRING),
    ("CLOB", NormalizedType.STRING),
    ("ENUM", NormalizedType.STRING),
]


def normalize_sql_type(raw_type: str) -> NormalizedType:
    """Map a dialect type string (``VARCHAR(255)``, ``NUMBER(38,0)``) → NormalizedType."""
    if not raw_type:
        return NormalizedType.UNKNOWN
    token = raw_type.upper()
    for needle, norm in _SQL_TYPE_RULES:
        if needle in token:
            return norm
    return NormalizedType.UNKNOWN


def normalize_pandas_dtype(series: pd.Series) -> NormalizedType:
    """Map a pandas Series dtype → NormalizedType (file connectors)."""
    dtype = series.dtype
    if pd.api.types.is_bool_dtype(dtype):
        return NormalizedType.BOOLEAN
    if pd.api.types.is_integer_dtype(dtype):
        return NormalizedType.INTEGER
    if pd.api.types.is_float_dtype(dtype):
        return NormalizedType.FLOAT
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return NormalizedType.DATETIME
    if pd.api.types.is_object_dtype(dtype):
        # Object columns may actually be parseable dates — sniff a small sample.
        if _looks_temporal(series):
            return NormalizedType.DATETIME
        return NormalizedType.STRING
    return NormalizedType.UNKNOWN


# Date-ish tokens in either ISO (YYYY-MM-DD / YYYY/MM) or day/month-first (M/D/YYYY, D-M-YY)
# layouts. Many real-world CSVs — Superstore, most US/EU exports — are NOT ISO, and missing them
# silently strips the only time dimension (no YoY, no forecast). The pd.to_datetime parse check
# below still guards against false positives, so a permissive hint is safe.
_DATE_HINT = re.compile(r"\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}")


def _looks_temporal(series: pd.Series, sample: int = 25) -> bool:
    """Cheap heuristic: do non-null string values parse as dates and look date-ish?"""
    vals = series.dropna().astype(str).head(sample)
    if vals.empty:
        return False
    if not vals.str.contains(_DATE_HINT).mean() > 0.8:
        return False
    parsed = pd.to_datetime(vals, errors="coerce")
    return parsed.notna().mean() > 0.8
