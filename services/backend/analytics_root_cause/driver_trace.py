"""Phase 71 — Driver Decision Trace (F007/F014)."""
from __future__ import annotations

from analytics_evaluation.models import DriverRecord, ParsedDashboard

from .models import DecisionStep, DecisionTrace


def trace_driver(dash: ParsedDashboard, driver: DriverRecord) -> DecisionTrace:
    bounds_ok = driver.contribution_pct is None or abs(driver.contribution_pct) <= 100.0
    steps = (
        DecisionStep("evidence", "Evidence text", driver.evidence or "(MISSING)"),
        DecisionStep("contribution", "Contribution to change",
                     f"{driver.contribution_pct:.1f}%" if driver.contribution_pct is not None else "(none)"),
        DecisionStep("bounds_check", "Contribution within [-100, 100]?", "yes" if bounds_ok else "NO — impossible"),
        DecisionStep("confidence", "Driver confidence",
                     f"{driver.confidence:.2f}" if driver.confidence is not None else "(none)"),
        DecisionStep("verdict", "Supported?",
                     "yes" if driver.evidence and bounds_ok else "no"),
    )
    return DecisionTrace(dash.dashboard_id, f"driver:{driver.title}", steps, False)


def trace_all_drivers(dash: ParsedDashboard) -> list[DecisionTrace]:
    return [trace_driver(dash, d) for d in dash.drivers]
