"""Phase 70, Step 6 — Recommendation Quality: evidence, causal path, actionability."""
from __future__ import annotations

from .models import Finding, ParsedDashboard

_LOW_CONFIDENCE = 0.3


def evaluate_recommendations(dash: ParsedDashboard) -> tuple[float | None, list[Finding]]:
    """None (n/a) when the dashboard has no recommendations at all."""
    if not dash.recommendations:
        return None, []

    findings: list[Finding] = []
    good = 0
    for r in dash.recommendations:
        ok = True
        has_support = bool((r.rationale or "").strip() or r.supporting_drivers or r.supporting_risks
                            or r.supporting_forecasts)
        if not has_support:
            findings.append(Finding("F003", "high", dash.dashboard_id,
                                     f"Recommendation '{r.title}' has no rationale and no supporting "
                                     f"drivers/risks/forecasts — unsupported."))
            ok = False
        if not (r.action or "").strip():
            findings.append(Finding("F011", "high", dash.dashboard_id,
                                     f"Recommendation '{r.title}' has no concrete action text — not "
                                     f"actionable."))
            ok = False
        if r.confidence is not None and r.confidence < _LOW_CONFIDENCE:
            findings.append(Finding("F003", "low", dash.dashboard_id,
                                     f"Recommendation '{r.title}' has low confidence ({r.confidence:.2f})."))
        if ok:
            good += 1

    return 100.0 * good / len(dash.recommendations), findings
