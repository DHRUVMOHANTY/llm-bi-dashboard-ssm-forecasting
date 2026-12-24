"""
Phase 66B Ruleset 2 — Derived KPI Validation.

The semantic model layer (``semantic_model/calculated_measures.py``) already refuses to
*synthesize* a calculated measure (e.g. Revenue = Price × Quantity) unless its source columns
exist — a derived KPI structurally cannot be computed from data that isn't there, by construction.
What CAN still happen post-computation is a division-by-zero or empty-cohort blow-up inside a
ratio/rate calculation (e.g. a rate whose denominator was 0 for the current period), which surfaces
as ``NaN``/``Infinity`` rather than a fabricated number. This module catches exactly that: a
figure value or YoY delta that is present but not a real, finite number is "NOT COMPUTABLE," not
zero and not omittable-as-if-nothing-happened.
"""

from __future__ import annotations

import math

from .models import RULE_DERIVED_KPI, SEVERITY_HIGH, PlausibilityIssue


def _non_finite(x) -> bool:
    try:
        return isinstance(x, (int, float)) and (math.isnan(x) or math.isinf(x))
    except (TypeError, ValueError):
        return False


def check_derived_kpis(bundle) -> list[PlausibilityIssue]:
    """Flag any figure whose ``value`` or ``delta_pct`` is NaN/Infinity — a derived KPI that
    could not actually be computed for this period, not a real business figure."""
    issues: list[PlausibilityIssue] = []
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else None
    if not registry:
        return issues
    for metric, fig in registry.items():
        if _non_finite(getattr(fig, "value", None)):
            issues.append(PlausibilityIssue(
                rule=RULE_DERIVED_KPI, severity=SEVERITY_HIGH, subject=metric,
                message=f"{metric}'s value did not resolve to a real number (division-by-zero or "
                        "empty-cohort computation) — not a legitimate business figure.",
                action_taken="marked NOT COMPUTABLE",
            ))
        if _non_finite(getattr(fig, "delta_pct", None)):
            issues.append(PlausibilityIssue(
                rule=RULE_DERIVED_KPI, severity=SEVERITY_HIGH, subject=metric,
                message=f"{metric}'s year-over-year change did not resolve to a real number "
                        "(likely a zero prior-period base) — cannot be reported as a percentage.",
                action_taken="marked NOT COMPUTABLE",
            ))
    return issues


def sanitize_non_computable_figures(bundle, issues: list[PlausibilityIssue]) -> int:
    """Null out value/delta_pct for figures flagged NOT COMPUTABLE, stamping the same
    ``invalid_reason`` field Ruleset 1 uses (one shared, additive signal)."""
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else None
    if not registry:
        return 0
    flagged = {i.subject for i in issues if i.rule == RULE_DERIVED_KPI}
    n = 0
    for metric in flagged:
        fig = registry.get(metric)
        if fig is None:
            continue
        try:
            if _non_finite(getattr(fig, "value", None)):
                fig.value = None
            if _non_finite(getattr(fig, "delta_pct", None)):
                fig.delta_pct = None
            fig.invalid_reason = fig.invalid_reason or "Unavailable due to invalid metric computation."
            n += 1
        except Exception:
            continue
    return n
