"""
Detects business measure columns and ranks them as KPI candidates.
Uses multi-signal scoring: keyword match + variance + aggregation suitability.
"""

from __future__ import annotations
import re
from typing import Any

import pandas as pd

from semantic_parser.models import (
    AggregationStrategy,
    FormatHint,
    MeasureColumn,
)

# ── Keyword tables ─────────────────────────────────────────────────────────────

_CURRENCY_KW = {
    "revenue", "sales", "income", "profit", "earnings", "turnover", "gmv",
    "arpu", "arr", "mrr", "ltv", "clv", "price", "cost", "expense", "spend",
    "budget", "amount", "value", "total", "gross", "net", "ebitda", "margin",
    "payment", "transaction", "fee", "charge", "billing", "invoice",
}

_PERCENT_KW = {
    "rate", "ratio", "pct", "percent", "percentage", "share", "growth",
    "change", "variance", "margin", "yield", "conversion", "churn",
    "retention", "utilization", "efficiency", "accuracy",
}

_COUNT_KW = {
    "count", "number", "num", "qty", "quantity", "units", "orders",
    "customers", "users", "sessions", "visits", "clicks", "impressions",
    "leads", "tickets", "items", "records", "transactions", "headcount",
    "employees", "stores", "locations",
}

_GENERAL_MEASURE_KW = _CURRENCY_KW | _PERCENT_KW | _COUNT_KW

# Volume/physical unit keywords — override currency classification when present
# e.g. "Sales_Liters" has "sales" (currency) but also "liter" (volume) → COMPACT
_VOLUME_KW = {
    "liter", "litre", "liters", "litres", "volume", "vol",
    "kg", "ton", "tonne", "kwh", "mwh", "barrel", "gallon",
}

# Columns whose names suggest IDs / ordinals, NOT measures
_EXCLUDE_KW = {
    "id", "key", "code", "index", "rank", "seq", "no", "num",
    "zip", "pin", "postal",
}

# Point-in-time STOCK levels — a snapshot recorded on each row (headcount on a given date/business
# unit, an account balance, units on hand) — not an accumulating FLOW like orders/clicks/
# transactions. Summing a stock across rows/periods over-counts (Phase 64B: an HR dataset's
# per-row "headcount" summed across 1,200 daily/business-unit rows produced a nonsensical
# 910K-employee total). Checked before `_COUNT_KW` so it wins that overlap.
_STOCK_KW = {"headcount", "balance", "inventory", "on_hand", "stock_level", "occupancy"}

# Industry hints from column names
_INDUSTRY_MAP: dict[str, str] = {
    "fuel": "Oil & Gas / Retail",
    "petrol": "Oil & Gas / Retail",
    "diesel": "Oil & Gas / Retail",
    "inr": "India / Retail",
    "usd": "Finance / Global",
    "eur": "Finance / Europe",
    "patient": "Healthcare",
    "diagnosis": "Healthcare",
    "admission": "Healthcare",
    "student": "Education",
    "grade": "Education",
    "stock": "Finance / Equity",
    "ticker": "Finance / Equity",
    "employee": "HR / Workforce",
    "headcount": "HR / Workforce",
    "order": "E-commerce / Retail",
    "sku": "E-commerce / Retail",
    "campaign": "Marketing",
    "impression": "Marketing",
    "click": "Marketing",
}


def _normalise(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "_", name.lower())


def _keyword_score(norm: str) -> tuple[float, str | None]:
    """Return (score 0-1, matched keyword or None)."""
    parts = set(re.split(r"[_\s\-]+", norm))
    # exclude obvious IDs
    if parts & _EXCLUDE_KW:
        return 0.0, None
    for kw in sorted(_GENERAL_MEASURE_KW, key=len, reverse=True):
        if kw in norm:
            return 1.0, kw
    return 0.0, None


def _variance_score(series: pd.Series) -> float:
    """Coefficient of variation, capped at 1.0. High = interesting KPI."""
    mean = series.mean()
    if mean == 0:
        return 0.0
    cv = series.std() / abs(mean)
    return min(cv, 1.0)


def _aggregation_suitability(series: pd.Series, norm: str) -> tuple[AggregationStrategy, float]:
    """Infer the best aggregation and a suitability confidence.
    Keyword match takes priority — unique_ratio heuristic only fires when
    no keywords match AND values look like small integers (IDs/ordinals).
    """
    # Keyword match first — most reliable signal.
    # A "per-X" ratio ("cost_per_hire", "revenue_per_employee") is an intensive average — summing
    # it is meaningless regardless of which other keyword also matches — so this check runs first.
    if "_per_" in norm:
        return AggregationStrategy.AVG, 0.9
    # A stock/snapshot level (headcount, balance, inventory) must win over `_COUNT_KW`/`_CURRENCY_KW`
    # so "headcount" isn't summed just because it also reads as a count-ish noun.
    if any(kw in norm for kw in _STOCK_KW):
        return AggregationStrategy.AVG, 0.9
    if any(kw in norm for kw in _PERCENT_KW):
        return AggregationStrategy.AVG, 0.95
    if any(kw in norm for kw in _CURRENCY_KW):
        return AggregationStrategy.SUM, 0.95
    if any(kw in norm for kw in _COUNT_KW):
        # Count/quantity columns → SUM their values, not COUNT rows
        return AggregationStrategy.SUM, 0.9

    # No keyword match: use heuristics
    unique_ratio = series.nunique() / max(len(series), 1)
    # Small integers that are almost all unique → likely an ID/ordinal
    if unique_ratio > 0.9 and float(series.max()) < 10_000:
        return AggregationStrategy.COUNT, 0.1
    if series.mean() > 1000:
        return AggregationStrategy.SUM, 0.7
    return AggregationStrategy.AVG, 0.6


def _format_hint(norm: str, series: pd.Series) -> FormatHint:
    if any(kw in norm for kw in _PERCENT_KW):
        # Values between 0-1 → ratio; 0-100 → percent
        if series.max() <= 1.0:
            return FormatHint.RATIO
        return FormatHint.PERCENT
    # Volume units override currency: "Sales_Liters" → COMPACT, not CURRENCY
    if any(kw in norm for kw in _VOLUME_KW):
        return FormatHint.COMPACT
    if any(kw in norm for kw in _CURRENCY_KW):
        return FormatHint.CURRENCY
    if any(kw in norm for kw in _COUNT_KW):
        return FormatHint.COMPACT
    mean = series.mean()
    if abs(mean) >= 1_000_000:
        return FormatHint.COMPACT
    return FormatHint.NUMBER


def _suggested_title(name: str, kw: str | None) -> str:
    clean = re.sub(r"[_\-]+", " ", name).title()
    # Strip common suffixes that make titles ugly
    for suffix in (" Inr", " Usd", " Eur", " Gbp", " Pct", " Num"):
        if clean.endswith(suffix):
            clean = clean[: -len(suffix)]
    return clean.strip() or name


def detect_measures(
    df: pd.DataFrame,
    columns_metadata: list[dict[str, Any]],
) -> tuple[list[MeasureColumn], list[str]]:
    """
    Returns (measures, kpi_candidate_columns_ordered_by_rank).
    Phase 33.5: technical metadata columns (Milliseconds, Bytes, *_id, etc.) are blocked
    from becoming KPI candidates before scoring begins.
    """
    # Phase 33.5: filter out technical/metadata columns before any scoring
    try:
        from trust_layer.column_role_filter import is_technical_column
        numeric_cols = [c["name"] for c in columns_metadata
                        if c.get("dtype") == "numeric" and not is_technical_column(c["name"])]
    except ImportError:
        numeric_cols = [c["name"] for c in columns_metadata if c.get("dtype") == "numeric"]

    measures: list[MeasureColumn] = []

    for col in numeric_cols:
        if col not in df.columns:
            continue
        series = df[col].dropna()
        if len(series) == 0:
            continue

        norm = _normalise(col)
        kw_score, matched_kw = _keyword_score(norm)
        var_score = _variance_score(series)
        agg, agg_score = _aggregation_suitability(series, norm)
        fmt = _format_hint(norm, series)

        # Composite confidence = weighted average
        confidence = round(kw_score * 0.45 + var_score * 0.30 + agg_score * 0.25, 3)
        # Primary path: keyword match confirms intent.
        # Multilingual fallback: no keyword match but column has high variance and
        # a clear aggregation signal — likely a real measure in a non-English dataset.
        is_kpi = (confidence >= 0.35 and matched_kw is not None) or (
            matched_kw is None and var_score > 0.45 and agg_score >= 0.6
        )

        measures.append(
            MeasureColumn(
                column=col,
                confidence=confidence,
                aggregation=agg,
                format_hint=fmt,
                is_kpi_candidate=is_kpi,
                kpi_rank=0,           # filled in below after sorting
                variance_score=round(var_score, 4),
                keyword_match=matched_kw,
                suggested_title=_suggested_title(col, matched_kw),
            )
        )

    # Rank KPI candidates
    kpi_sorted = sorted(
        [m for m in measures if m.is_kpi_candidate],
        key=lambda m: m.confidence,
        reverse=True,
    )
    for rank, m in enumerate(kpi_sorted, start=1):
        m.kpi_rank = rank

    kpi_columns = [m.column for m in kpi_sorted]
    return measures, kpi_columns


def detect_industry(columns_metadata: list[dict[str, Any]]) -> str | None:
    """Guess industry from column names using keyword table."""
    all_names = " ".join(c["name"].lower() for c in columns_metadata)
    scores: dict[str, int] = {}
    for kw, industry in _INDUSTRY_MAP.items():
        if kw in all_names:
            scores[industry] = scores.get(industry, 0) + 1
    if not scores:
        return None
    return max(scores, key=lambda k: scores[k])
