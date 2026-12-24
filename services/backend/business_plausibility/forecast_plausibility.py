"""
Phase 66B Ruleset 4 — Forecast Plausibility.

A large projected move (the mission's own example: -44%) is not inherently wrong — SSM forecasts
on volatile series legitimately swing that much — but it must be ACCOMPANIED by the evidence that
makes it credible: a confidence figure, a best/worst scenario band (a confidence-interval proxy),
and a named driver explaining WHY. A large forecast missing all three is a red flag for "the model
extrapolated a plausible-looking number with nothing backing it," not a confirmed defect in the
number itself — so this rule downgrades the forecast's confidence rather than suppressing it
outright (that suppression only happens for genuinely impossible values, Ruleset 1/2)."""

from __future__ import annotations

from .models import RULE_FORECAST_PLAUSIBILITY, SEVERITY_MEDIUM, PlausibilityIssue

# A projected change at or beyond this magnitude requires justification before it's taken at
# face value — matches the mission's own "-44%" example as an in-scope case.
LARGE_FORECAST_ABS_PCT = 25.0


def _has_driver(bundle, metric: str) -> bool:
    for d in (getattr(bundle, "drivers", None) or []):
        if getattr(d, "metric", None) == metric:
            return True
    return False


def check_forecast_plausibility(bundle, decision_pkg) -> list[PlausibilityIssue]:
    """Ruleset 4: every LARGE forecast must carry confidence + a scenario band + a named driver,
    or its evidence gaps are enumerated (not just a bare confidence number)."""
    issues: list[PlausibilityIssue] = []
    figures = getattr(bundle, "figures", None)
    registry = getattr(figures, "figures", None) if figures is not None else None
    if not registry:
        return issues
    for metric, fig in registry.items():
        growth = getattr(fig, "forecast_growth", None)
        if growth is None or abs(growth) < LARGE_FORECAST_ABS_PCT:
            continue
        gaps: list[str] = []
        if getattr(fig, "confidence", None) is None:
            gaps.append("no confidence figure")
        if getattr(fig, "scenario_best", None) is None or getattr(fig, "scenario_worst", None) is None:
            gaps.append("no best/worst scenario band")
        if not _has_driver(bundle, metric):
            gaps.append("no named driver explaining the move")
        evidence_ok = (decision_pkg is not None and getattr(decision_pkg, "metric", None) == metric
                       and bool(getattr(decision_pkg, "supporting_evidence", None)))
        if evidence_ok and gaps and "no named driver explaining the move" in gaps:
            gaps.remove("no named driver explaining the move")
        if gaps:
            issues.append(PlausibilityIssue(
                rule=RULE_FORECAST_PLAUSIBILITY, severity=SEVERITY_MEDIUM, subject=metric,
                message=(f"{metric}'s forecast projects a large move ({growth:+.1f}%) but is "
                         f"missing: {', '.join(gaps)}."),
                action_taken="forecast confidence marked LOW",
            ))
    return issues
