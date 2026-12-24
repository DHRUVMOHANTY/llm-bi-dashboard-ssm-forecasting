"""
Phase 33.5 — Technical Column Filter.

The Chinook failure: Track.Milliseconds was included in the semantic model's
measure candidates. 2,240 purchased tracks × ~630,000ms average = 1.41 billion ms.
This appeared as "1413.75M" on the Executive KPI Summary slide — a meaningless number.

Technical metadata columns (IDs, bytes, timestamps, duration in milliseconds,
checksums, hashes) must never become executive KPIs or strategic metrics.

Blocking is pattern-based and exact-match. The filter is intentionally conservative:
it only blocks columns that are unambiguously technical — never legitimate measures.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


# Exact column names that are always technical (case-insensitive)
_BLOCKED_EXACT: frozenset[str] = frozenset({
    "id", "bytes", "milliseconds", "seconds", "minutes",
    "created_at", "updated_at", "deleted_at", "modified_at",
    "inserted_at", "timestamp", "created", "modified", "updated",
    "hash", "checksum", "guid", "uuid", "rowguid", "rowversion",
    "version", "etag", "fingerprint", "nonce", "token",
    "password", "salt", "encrypted", "encoded",
    "latitude", "longitude", "lat", "lon", "lng",
    "sort_order", "display_order", "rank_order", "position",
    "is_active", "is_deleted", "is_enabled", "is_visible",
    "row_number", "seq", "sequence",
})

# Suffix patterns that identify technical columns regardless of prefix
# Covers both snake_case (_id) and camelCase (Id) conventions
_BLOCKED_SUFFIX_PATTERNS: list[re.Pattern] = [
    re.compile(r"_id$", re.IGNORECASE),
    re.compile(r"Id$"),                        # camelCase: TrackId, InvoiceId, AlbumId
    re.compile(r"_key$", re.IGNORECASE),
    re.compile(r"_hash$", re.IGNORECASE),
    re.compile(r"_guid$", re.IGNORECASE),
    re.compile(r"_uuid$", re.IGNORECASE),
    re.compile(r"_bytes$", re.IGNORECASE),
    re.compile(r"_ms$", re.IGNORECASE),
    re.compile(r"_millis$", re.IGNORECASE),
    re.compile(r"_milliseconds$", re.IGNORECASE),
    re.compile(r"_seconds$", re.IGNORECASE),
    re.compile(r"_at$", re.IGNORECASE),        # created_at, updated_at
    re.compile(r"_ts$", re.IGNORECASE),        # event_ts, log_ts
    re.compile(r"_seq$", re.IGNORECASE),
    re.compile(r"_num$", re.IGNORECASE),       # row_num, seq_num
    re.compile(r"_flag$", re.IGNORECASE),
    re.compile(r"_bool$", re.IGNORECASE),
]

# Prefix patterns that identify technical columns
_BLOCKED_PREFIX_PATTERNS: list[re.Pattern] = [
    re.compile(r"^is_", re.IGNORECASE),        # is_active, is_deleted
    re.compile(r"^has_", re.IGNORECASE),       # has_invoice, has_track
    re.compile(r"^can_", re.IGNORECASE),
    re.compile(r"^raw_", re.IGNORECASE),
    re.compile(r"^_", re.IGNORECASE),          # private columns by convention
]

# Column names that sound like duration and should be converted, not treated as KPIs.
# These should be flagged for conversion (ms → minutes, bytes → MB) if needed.
_DURATION_COLUMNS: frozenset[str] = frozenset({
    "milliseconds", "duration_ms", "track_duration", "play_duration",
    "duration", "length_ms", "audio_length",
})
_SIZE_COLUMNS: frozenset[str] = frozenset({
    "bytes", "file_size", "size_bytes", "track_bytes", "audio_bytes",
})


@dataclass
class ColumnRoleReport:
    """Result of column role classification."""
    column: str
    is_technical: bool
    role: str                   # "id" | "timestamp" | "duration_ms" | "size_bytes" | "flag" | "hash" | "business"
    reason: str = ""
    conversion_hint: str = ""   # if the column could be converted to a useful metric


def is_technical_column(column: str) -> bool:
    """
    Return True if the column is a technical metadata column that must not
    appear as an executive KPI or strategic metric.
    """
    col = (column or "").strip()
    col_lower = col.lower()

    # Exact match (normalized: remove spaces/underscores for comparison)
    normalized = re.sub(r"[\s_-]+", "", col_lower)
    for blocked in _BLOCKED_EXACT:
        if col_lower == blocked or normalized == re.sub(r"[\s_-]+", "", blocked):
            return True

    # Suffix patterns
    for pattern in _BLOCKED_SUFFIX_PATTERNS:
        if pattern.search(col):
            return True

    # Prefix patterns
    for pattern in _BLOCKED_PREFIX_PATTERNS:
        if pattern.match(col):
            return True

    return False


def classify_column(column: str) -> ColumnRoleReport:
    """Return a detailed classification of a column's role."""
    col = (column or "").strip()
    col_lower = col.lower()

    if col_lower in _DURATION_COLUMNS:
        return ColumnRoleReport(
            column=col, is_technical=True, role="duration_ms",
            reason="Duration in milliseconds is a technical metadata field.",
            conversion_hint="Convert to minutes or hours if display is needed: value / 60000.",
        )

    if col_lower in _SIZE_COLUMNS:
        return ColumnRoleReport(
            column=col, is_technical=True, role="size_bytes",
            reason="File size in bytes is a technical metadata field.",
            conversion_hint="Convert to MB if display is needed: value / 1048576.",
        )

    if re.match(r".*_id$", col_lower, re.IGNORECASE) or col_lower == "id":
        return ColumnRoleReport(
            column=col, is_technical=True, role="id",
            reason="Primary or foreign key — not a business metric.",
        )

    if re.match(r".*_at$", col_lower) or col_lower in ("created_at", "updated_at", "timestamp"):
        return ColumnRoleReport(
            column=col, is_technical=True, role="timestamp",
            reason="Audit timestamp — not a business metric.",
        )

    if col_lower in ("hash", "checksum", "guid", "uuid", "rowguid"):
        return ColumnRoleReport(
            column=col, is_technical=True, role="hash",
            reason="Technical identifier / hash — not a business metric.",
        )

    if re.match(r"^is_", col_lower) or re.match(r"^has_", col_lower):
        return ColumnRoleReport(
            column=col, is_technical=True, role="flag",
            reason="Boolean flag — not a quantitative business metric.",
        )

    if is_technical_column(col):
        return ColumnRoleReport(
            column=col, is_technical=True, role="technical",
            reason="Matches a known technical column pattern.",
        )

    return ColumnRoleReport(column=col, is_technical=False, role="business")


def filter_measure_candidates(
    columns: list[str],
) -> tuple[list[str], list[ColumnRoleReport]]:
    """
    Filter a list of column candidates, returning only business-valid measures.

    Returns:
        (business_columns, technical_reports)
        business_columns: columns safe to use as executive KPIs
        technical_reports: list of ColumnRoleReport for blocked columns
    """
    business: list[str] = []
    blocked: list[ColumnRoleReport] = []

    for col in columns:
        report = classify_column(col)
        if report.is_technical:
            blocked.append(report)
        else:
            business.append(col)

    return business, blocked


def validate_kpi_set(kpi_columns: list[str]) -> tuple[list[str], list[str]]:
    """
    Validate a set of KPI columns. Returns (valid_kpis, rejection_reasons).
    Use before rendering the executive KPI summary slide.
    """
    valid: list[str] = []
    reasons: list[str] = []

    for col in kpi_columns:
        report = classify_column(col)
        if report.is_technical:
            reason = (
                f"KPI '{col}' rejected: {report.reason}"
                + (f" {report.conversion_hint}" if report.conversion_hint else "")
            )
            reasons.append(reason)
        else:
            valid.append(col)

    return valid, reasons
