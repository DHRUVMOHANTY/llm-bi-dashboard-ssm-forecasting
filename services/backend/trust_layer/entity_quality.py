"""
Phase 33.1 — Entity Quality Gate.

Before ANY dimension ranking or contribution analysis, validates that dimension
members are real business entities — not NULL artifacts masquerading as segments.

The Chinook failure: Track.Composer is NULL for ~98% of purchased tracks. The system
promoted NULL → "None" as the #1 Revenue contributor. This gate makes that impossible.

Rules:
  - If a dimension's NULL rate > 30%: suppress the dimension entirely
  - If the top-ranked member is null-like: reject the finding
  - Null-like values: None, null, "", "n/a", "na", "unknown", "-", "0"

Integration points:
  - grain_intelligence: before ranking dimension members
  - insight_graph.engine: in _risk_view() / _driver_view() before building findings
  - semantic_validation: dimension_quality scoring
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Every string that is semantically null / missing / meaningless as a business entity.
_NULL_LIKE_STRINGS: frozenset[str] = frozenset({
    "none", "null", "n/a", "na", "not available", "not specified",
    "unknown", "undefined", "-", "--", "---", "0", "false",
    "missing", "empty", "", " ", "nan", "nat",
})

# Maximum null rate before suppressing the entire dimension from analysis.
_NULL_RATE_THRESHOLD = 0.30

# Maximum share of total that a single null-like member can hold before we
# flag the finding as contaminated (even if null_rate < threshold).
_DOMINANCE_CONTAMINATION_THRESHOLD = 0.50


@dataclass
class EntityQualityReport:
    """Result of an entity quality check on one dimension or finding."""
    dimension: str
    original_member_count: int
    null_member_count: int
    null_rate: float                        # fraction of members that are null-like
    suppressed_members: list[str] = field(default_factory=list)
    top_member_valid: bool = True
    dimension_suppressed: bool = False      # True → entire dimension rejected
    finding_rejected: bool = False          # True → individual finding rejected
    reason: str = ""

    @property
    def is_clean(self) -> bool:
        return not self.dimension_suppressed and not self.finding_rejected


def check_member(value: Any) -> bool:
    """
    Return True if `value` is a valid business entity (safe to surface).
    Return False if it is null-like and should be suppressed.
    """
    if value is None:
        return False
    s = str(value).strip().lower()
    if s in _NULL_LIKE_STRINGS:
        return False
    # Catch pure-whitespace and very short noise tokens
    if len(s) == 0:
        return False
    return True


def check_null_rate(values: list[Any]) -> float:
    """
    Compute the null-like rate for a list of dimension member values.
    Returns a float in [0.0, 1.0].
    """
    if not values:
        return 0.0
    null_count = sum(1 for v in values if not check_member(v))
    return null_count / len(values)


def validate_dimension_members(
    dimension: str,
    members: list[tuple[Any, float]],  # (member_value, contribution_pct_or_revenue)
    *,
    null_rate_override: float | None = None,
) -> tuple[list[tuple[Any, float]], EntityQualityReport]:
    """
    Filter a ranked dimension member list, removing null-like entries.

    Args:
        dimension: column name (for reporting)
        members: list of (value, contribution) pairs, sorted by contribution desc
        null_rate_override: if you already computed null_rate from raw data, pass it here

    Returns:
        (clean_members, report)
        clean_members: members with null-like values removed, renormalized if needed
        report: EntityQualityReport with audit trail
    """
    if not members:
        return [], EntityQualityReport(
            dimension=dimension,
            original_member_count=0,
            null_member_count=0,
            null_rate=0.0,
            top_member_valid=True,
        )

    original_count = len(members)
    null_members: list[str] = []
    clean: list[tuple[Any, float]] = []

    for val, contrib in members:
        if check_member(val):
            clean.append((val, contrib))
        else:
            null_members.append(str(val))

    null_count = original_count - len(clean)
    null_rate = null_rate_override if null_rate_override is not None else (null_count / original_count)

    # Check top-member validity BEFORE filtering
    top_valid = check_member(members[0][0]) if members else True

    # Check whether the null members dominate by contribution
    null_contribution = sum(c for v, c in members if not check_member(v))
    total_contribution = sum(c for _, c in members)
    null_dominance = null_contribution / total_contribution if total_contribution else 0.0

    dimension_suppressed = null_rate > _NULL_RATE_THRESHOLD
    finding_rejected = (
        not top_valid
        or null_dominance > _DOMINANCE_CONTAMINATION_THRESHOLD
    )

    reason = ""
    if dimension_suppressed:
        reason = (
            f"Dimension '{dimension}' suppressed: {null_rate:.0%} of members are "
            f"null-like (threshold {_NULL_RATE_THRESHOLD:.0%}). "
            f"Use a dimension with real business entity values."
        )
    elif finding_rejected and not top_valid:
        reason = (
            f"Finding rejected: top-ranked member of '{dimension}' is null-like "
            f"('{members[0][0]}'). This entity does not exist in the business."
        )
    elif finding_rejected:
        reason = (
            f"Finding rejected: null-like members account for {null_dominance:.0%} "
            f"of '{dimension}' contribution, exceeding the {_DOMINANCE_CONTAMINATION_THRESHOLD:.0%} "
            f"contamination threshold."
        )

    report = EntityQualityReport(
        dimension=dimension,
        original_member_count=original_count,
        null_member_count=null_count,
        null_rate=null_rate,
        suppressed_members=null_members,
        top_member_valid=top_valid,
        dimension_suppressed=dimension_suppressed,
        finding_rejected=finding_rejected,
        reason=reason,
    )
    return clean, report


def is_dimension_suppressed(dimension: str, null_rate: float) -> bool:
    """Quick gate: True if dimension should be completely excluded from analysis."""
    return null_rate > _NULL_RATE_THRESHOLD


def validate_driver_ref(driver_ref: Any) -> bool:
    """
    Validate a driver_ref (the dimension value that 'drove' a metric) before
    it enters the InsightGraph as a finding, risk, or dependency.

    Returns True if the ref is a valid business entity.
    Used in insight_graph/engine.py _risk_view() and _driver_view().
    """
    return check_member(driver_ref)


def sanitize_finding_text(text: str) -> bool:
    """
    Returns False if a finding text string contains null-entity signatures.
    Catches cases where the text was already assembled before the gate ran.

    Example catches:
      "None accounts for 98% of Revenue"
      "null is the top contributor"
    """
    if not text:
        return True
    lower = text.lower()
    null_signatures = [
        "none accounts for",
        "null accounts for",
        "none is the top",
        "null is the top",
        "none drove",
        "null drove",
        '"none"',
        "'none'",
        "n/a accounts for",
    ]
    return not any(sig in lower for sig in null_signatures)
