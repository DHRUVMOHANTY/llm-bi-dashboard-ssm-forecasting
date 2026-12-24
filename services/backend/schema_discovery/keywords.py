"""
Deterministic keyword lexicons for semantic inference. Centralized so the
classifier stays declarative and the vocabularies are easy to audit/extend.

Matching is word-boundary aware (see ``matches``) so "order_id" matches the
"id" identifier hint without "video" matching it.
"""

from __future__ import annotations

import re

# Measure name hints → strongly numeric/aggregatable business quantities.
MEASURE_KEYWORDS = (
    "revenue", "sales", "amount", "total", "price", "cost", "profit", "margin",
    "quantity", "qty", "count", "units", "volume", "spend", "budget", "value",
    "income", "expense", "balance", "gmv", "arr", "mrr", "ltv", "cac",
    # common additive monetary line items (unambiguous business measures that lack one of the
    # core words above — without these, FIX 3's "evidence required" rule drops real measures).
    # ("discount" excluded — ambiguous $ vs %; "payment" excluded — it matches payment_installments
    # / payment_sequential which are counts/ordinals, and payment_value is already caught by "value".)
    "freight", "shipping", "fee", "charge", "commission",
    # domain-agnostic additive performance/engagement metrics (so sports/SaaS/marketplace
    # datasets surface a real measure instead of falling back to vanity entity counts)
    "points", "wins", "goals", "rentals", "bookings", "sessions", "clicks", "impressions",
)

# Columns that are ratios/percentages — must NOT be summed.
RATIO_KEYWORDS = (
    "rate", "ratio", "percent", "pct", "margin", "share", "conversion",
    "ctr", "cpc", "roi", "yield", "utilization", "occupancy",
)

# Averageable-only numerics (per-row intensive quantities).
AVERAGEABLE_KEYWORDS = (
    "age", "temperature", "temp", "rating", "score", "rank", "index",
    "weight", "height", "duration", "latency", "speed", "price",
)

# Identifier hints (joinable keys).
IDENTIFIER_SUFFIXES = ("_id", "_key", "_code", "_uuid", "_no", "_num")
IDENTIFIER_KEYWORDS = ("id", "key", "code", "uuid", "guid", "sku", "isbn", "ssn")

# Time / date hints.
TIME_KEYWORDS = (
    "date", "time", "timestamp", "datetime", "day", "month", "year", "quarter",
    "week", "period", "created", "updated", "modified", "occurred", "_at", "_on",
)

# Geographic dimension hints.
GEO_KEYWORDS = (
    "country", "region", "state", "province", "city", "zip", "postal",
    "latitude", "longitude", "location", "territory", "continent",
)

# Free-text / descriptive hints (high-cardinality labels, not slice dimensions).
DESCRIPTIVE_KEYWORDS = (
    "name", "description", "desc", "notes", "comment", "title", "address",
    "email", "url", "message", "text", "summary",
)


def matches(column: str, keywords) -> str | None:
    """Return the first keyword that appears as a word/affix in ``column``, else None."""
    low = column.lower()
    for kw in keywords:
        if kw.startswith("_"):
            if low.endswith(kw):
                return kw
        elif re.search(rf"(^|[^a-z]){re.escape(kw)}([^a-z]|$)", low):
            return kw
    return None


def ends_with_id(column: str) -> str | None:
    low = column.lower()
    for suf in IDENTIFIER_SUFFIXES:
        if low.endswith(suf):
            return suf
    # Bare "id" only as a standalone token — NOT the tail of an ordinary word like
    # "grid"/"valid"/"hybrid"/"solid". Separated forms (customer_id, CustomerID→"customer_id"
    # after normalization) are caught by the IDENTIFIER_SUFFIXES above; "product id" is caught by
    # the word-boundary keyword matcher on the normalized name.
    if low == "id":
        return "id"
    return None
