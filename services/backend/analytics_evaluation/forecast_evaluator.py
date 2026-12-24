"""Phase 70, Step 9 (forecast half) — Forecast Quality: confidence, scenario band, quality label."""
from __future__ import annotations

from .models import Finding, ParsedDashboard


def evaluate_forecasts(dash: ParsedDashboard) -> tuple[float | None, list[Finding]]:
    """None (n/a) when the dashboard renders no forecast at all."""
    if not dash.forecasts:
        return None, []

    findings: list[Finding] = []
    good = 0
    for f in dash.forecasts:
        ok = True
        if f.confidence is None:
            findings.append(Finding("F005", "medium", dash.dashboard_id,
                                     f"Forecast for '{f.metric}' has no confidence figure attached — generic."))
            ok = False
        if not f.has_scenarios:
            findings.append(Finding("F005", "low", dash.dashboard_id,
                                     f"Forecast for '{f.metric}' has no best/worst-case scenario narrative."))
        if not f.quality_label:
            ok = False
        if ok:
            good += 1

    return 100.0 * good / len(dash.forecasts), findings
