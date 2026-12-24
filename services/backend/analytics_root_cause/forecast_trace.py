"""Phase 71 — Forecast Decision Trace (F005)."""
from __future__ import annotations

from analytics_evaluation.models import ForecastRecord, ParsedDashboard

from .models import DecisionStep, DecisionTrace


def trace_forecast(dash: ParsedDashboard, forecast: ForecastRecord) -> DecisionTrace:
    steps = (
        DecisionStep("confidence", "Forecast confidence",
                     f"{forecast.confidence:.2f}" if forecast.confidence is not None else "(MISSING)"),
        DecisionStep("quality_label", "Forecast quality label", forecast.quality_label or "(none)"),
        DecisionStep("scenarios", "Best/worst-case scenario band rendered?",
                     "yes" if forecast.has_scenarios else "no"),
        DecisionStep("verdict", "Generic (F005) or specific?",
                     "generic" if forecast.confidence is None or not forecast.has_scenarios else "specific"),
    )
    return DecisionTrace(dash.dashboard_id, f"forecast:{forecast.metric}", steps, False)


def trace_all_forecasts(dash: ParsedDashboard) -> list[DecisionTrace]:
    return [trace_forecast(dash, f) for f in dash.forecasts]
