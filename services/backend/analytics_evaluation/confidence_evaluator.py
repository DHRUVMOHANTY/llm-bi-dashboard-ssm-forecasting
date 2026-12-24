"""
Phase 70, Step 8 — Confidence.

Verifies a dashboard's headline confidence score is actually supported by the SAME factor
breakdown v2.0's confidence engine already attaches (``forecastConfidence``/``entityConfidence``/
``riskCertainty``/``opportunityQuality``/``driverReliability``/``traceability``) rather than being
an unexplained bare number — and flags inflation: a score materially higher than the average of its
own supporting factors, or a "High" label resting on a weak factor.
"""
from __future__ import annotations

from .models import ConfidenceRecord, Finding, ParsedDashboard

_INFLATION_MARGIN = 25.0
_WEAK_FACTOR = 40.0


def evaluate_confidence(dash: ParsedDashboard) -> tuple[float | None, list[Finding]]:
    """None (n/a) when no confidence score is rendered on this dashboard at all."""
    c: ConfidenceRecord = dash.confidence
    if c.score is None:
        return None, []

    findings: list[Finding] = []
    if not c.factors and not c.reasons:
        findings.append(Finding(
            "F008", "medium", dash.dashboard_id,
            f"Confidence is {c.score:.1f} but no supporting factors or reasons are attached to it "
            f"— an unexplained confidence figure."))
        return 40.0, findings

    if c.factors:
        avg_factor = sum(c.factors.values()) / len(c.factors)
        if c.score > avg_factor + _INFLATION_MARGIN:
            findings.append(Finding(
                "F008", "high", dash.dashboard_id,
                f"Confidence score {c.score:.1f} exceeds the average of its own supporting factors "
                f"({avg_factor:.1f}) by more than {_INFLATION_MARGIN:.0f} points — possible "
                f"confidence inflation."))
        if c.label.lower() == "high" and any(v < _WEAK_FACTOR for v in c.factors.values()):
            weak = [k for k, v in c.factors.items() if v < _WEAK_FACTOR]
            findings.append(Finding(
                "F008", "medium", dash.dashboard_id,
                f"Confidence labeled 'High' despite a weak (<{_WEAK_FACTOR:.0f}) supporting factor: "
                f"{', '.join(weak)}."))

    score = max(0.0, 100.0 - 25.0 * len(findings))
    return score, findings
