"""
Semantic Integrity score (Step 7) — four equally-weighted, named factors summing to 100,
the same "itemized, never a bare percentage" discipline ``executive_metric_intelligence.
importance.score_business_importance`` already established for Business Importance.
"""
from __future__ import annotations

from .models import IntegrityBreakdown, SemanticClassification, SemanticWarning

_W = 25.0  # four factors, 25 points each


def semantic_integrity_score(classification: SemanticClassification,
                             warning: SemanticWarning | None,
                             *, has_value: bool = True) -> IntegrityBreakdown:
    correct_type = classification.semantic_type.value != "unknown"
    correct_unit = warning is None or warning.code != "incorrect_unit"
    valid_range = warning is None or warning.code != "impossible_range"
    correct_formatting = warning is None or warning.code != "format_mismatch"

    score = (
        (_W if correct_unit else 0.0)
        + (_W if correct_type else 0.0)
        + (_W if valid_range else 0.0)
        + (_W if correct_formatting else 0.0)
    )
    return IntegrityBreakdown(name=classification.name, score=score, correct_unit=correct_unit,
                              correct_type=correct_type, valid_range=valid_range,
                              correct_formatting=correct_formatting)


def aggregate_integrity(breakdowns: list[IntegrityBreakdown]) -> float:
    """The dashboard-level Semantic Integrity score (Step 7's headline "98%") — the plain
    average of every scored metric's own breakdown. 100.0 (vacuously perfect) when nothing
    was scored, matching the platform's own "empty is never a penalty" convention."""
    if not breakdowns:
        return 100.0
    return round(sum(b.score for b in breakdowns) / len(breakdowns), 1)
