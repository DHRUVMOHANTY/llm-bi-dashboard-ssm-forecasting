"""
Narrative polarity classification (Phase 22, slice 7).

``classify_polarity(findings)`` decides the overall story polarity from a set of scored
findings, weighting each by its importance (the finding score already folds in metric
importance + magnitude + confidence — see Slice 2's importance-weighted findings). The
dominance rule guarantees the spec's invariant: a positive trend can't be framed as risk
unless negative signals out-weigh it (and vice versa).

Duck-typed over any finding with ``severity``, ``magnitude_pct``, ``score``, ``title``,
``kind`` — works for both the narrative_planner.Finding (presentation) and the semantic
findings path, so framing is consistent across dashboards, decks, and the studio.
"""

from __future__ import annotations

from .models import Polarity, PolarityAssessment

# A polarity must out-weigh the other by this factor to "dominate"; otherwise it's mixed.
_DOMINANCE = 1.25
# Warnings (a high spread, an outlier) are concerns but softer than an outright decline.
_WARNING_FACTOR = 0.6


def classify_polarity(findings: list) -> PolarityAssessment:
    """Importance-weighted positive/negative/neutral/mixed verdict over the findings."""
    pos_w = neg_w = neu_w = 0.0
    pos: list = []
    neg: list = []
    for f in findings:
        w = max(float(getattr(f, "score", 0.0)), 1.0)
        polarity = _finding_polarity(f)
        if polarity is Polarity.POSITIVE:
            pos_w += w
            pos.append(f)
        elif polarity is Polarity.NEGATIVE:
            factor = _WARNING_FACTOR if getattr(f, "severity", "") == "warning" else 1.0
            neg_w += w * factor
            neg.append(f)
        else:
            neu_w += w

    verdict = _verdict(pos_w, neg_w)

    if verdict is Polarity.POSITIVE:
        dominant, supporting = pos, neg
    elif verdict is Polarity.NEGATIVE:
        dominant, supporting = neg, pos
    elif verdict is Polarity.MIXED:
        # Both sides matter; lead with whichever side is heavier.
        dominant, supporting = (neg, pos) if neg_w >= pos_w else (pos, neg)
    else:
        dominant, supporting = [], []

    return PolarityAssessment(
        polarity=verdict,
        positive_weight=round(pos_w, 2),
        negative_weight=round(neg_w, 2),
        neutral_weight=round(neu_w, 2),
        dominant_signals=[_title(f) for f in _top(dominant)],
        supporting_signals=[_title(f) for f in _top(supporting)],
        narrative_reason=_reason(verdict, pos_w, neg_w, dominant),
    )


# ── per-finding + verdict logic ────────────────────────────────────────────────────

def _finding_polarity(f) -> Polarity:
    sev = getattr(f, "severity", "info")
    if sev == "positive":
        return Polarity.POSITIVE
    if sev in ("negative", "warning"):
        return Polarity.NEGATIVE
    # info-severity time moves still carry a direction.
    if getattr(f, "kind", None) == "kpi_move":
        mag = getattr(f, "magnitude_pct", None)
        if mag is not None and mag > 1:
            return Polarity.POSITIVE
        if mag is not None and mag < -1:
            return Polarity.NEGATIVE
    return Polarity.NEUTRAL


def _verdict(pos_w: float, neg_w: float) -> Polarity:
    if pos_w <= 0.0 and neg_w <= 0.0:
        return Polarity.NEUTRAL
    if pos_w > neg_w * _DOMINANCE:
        return Polarity.POSITIVE
    if neg_w > pos_w * _DOMINANCE:
        return Polarity.NEGATIVE
    return Polarity.MIXED                # both sides material, neither dominates


# ── helpers ─────────────────────────────────────────────────────────────────────

def _top(items: list, n: int = 3) -> list:
    return sorted(items, key=lambda f: float(getattr(f, "score", 0.0)), reverse=True)[:n]


def _title(f) -> str:
    return getattr(f, "title", None) or getattr(f, "column", "signal")


def _reason(verdict: Polarity, pos_w: float, neg_w: float, dominant: list) -> str:
    lead = _title(_top(dominant, 1)[0]) if dominant else "no strong signal"
    if verdict is Polarity.POSITIVE:
        return f"Positive signals dominate ({pos_w:.0f} vs {neg_w:.0f}); led by {lead}."
    if verdict is Polarity.NEGATIVE:
        return f"Negative signals dominate ({neg_w:.0f} vs {pos_w:.0f}); led by {lead}."
    if verdict is Polarity.MIXED:
        return f"Signals are balanced ({pos_w:.0f} up vs {neg_w:.0f} down); a transition picture."
    return "No material directional signal; performance is steady."
