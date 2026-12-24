"""Phase 70, Step 6 (driver half) — driver support quality (F007, F014)."""
from __future__ import annotations

from .models import Finding, ParsedDashboard

_MIN_CONFIDENCE = 0.3


def evaluate_drivers(dash: ParsedDashboard) -> tuple[float | None, list[Finding]]:
    """None (n/a) when the dashboard has no drivers at all — absence is not itself a failure."""
    if not dash.drivers:
        return None, []

    findings: list[Finding] = []
    supported = 0
    for d in dash.drivers:
        ok = True
        if not (d.evidence or "").strip():
            findings.append(Finding("F007", "medium", dash.dashboard_id,
                                     f"Driver '{d.title}' has no supporting evidence text."))
            ok = False
        if d.confidence is not None and d.confidence < _MIN_CONFIDENCE:
            findings.append(Finding("F007", "medium", dash.dashboard_id,
                                     f"Driver '{d.title}' has low confidence ({d.confidence:.2f}) with "
                                     f"no additional corroboration."))
            ok = False
        if d.contribution_pct is not None and abs(d.contribution_pct) > 100.0:
            findings.append(Finding("F014", "high", dash.dashboard_id,
                                     f"Driver '{d.title}' claims a {d.contribution_pct:.0f}% "
                                     f"contribution to change — exceeds logical bounds (>100%)."))
            ok = False
        if ok:
            supported += 1

    return 100.0 * supported / len(dash.drivers), findings
