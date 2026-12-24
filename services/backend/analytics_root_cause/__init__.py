"""
Phase 71 — Failure Attribution & Root Cause Analysis Engine.

Traces every Phase 70 finding back to a responsible module and deterministic rule, clusters
failures, ranks module/rule impact, detects cross-stage cascades, explains confidence as named
deductions, and produces a priority-ranked repair matrix. No UI changes, no LLM, no new reasoning.

Entry point: :func:`run_root_cause_analysis`.
"""
from __future__ import annotations

import analytics_evaluation as ae

from . import (
    confidence_trace, driver_trace, failure_attributor, forecast_trace, headline_trace,
    objective_trace, recommendation_trace, report_generator, trace_graph,
)
from .models import Attribution, CascadeChain, ConfidenceBreakdown, DecisionTrace

__all__ = ["run_root_cause_analysis", "Attribution", "DecisionTrace", "CascadeChain", "ConfidenceBreakdown"]


async def run_root_cause_analysis(*, fill_missing_domains: bool = False,
                                   report_dir: str | None = None) -> dict:
    """Full Phase 71 pipeline. Re-runs Phase 70's evaluation fresh (deterministic, reproducible —
    matches Phase 70's own "reproducible by re-running" precedent) rather than depending on any
    persisted Phase 70 state, then adds this phase's attribution/trace/cascade layer on top."""
    evaluation = await ae.run_evaluation(fill_missing_domains=fill_missing_domains)
    dashboards = evaluation["dashboards"]
    scores = evaluation["scores"]
    scores_by_id = {s.dashboard_id: s for s in scores}

    attributions: list[Attribution] = []
    headline_traces: list[DecisionTrace] = []
    objective_traces: list[DecisionTrace] = []
    recommendation_traces: list[DecisionTrace] = []
    driver_traces: list[DecisionTrace] = []
    forecast_traces: list[DecisionTrace] = []
    confidence_breakdowns: list[ConfidenceBreakdown] = []

    for dash in dashboards:
        score = scores_by_id.get(dash.dashboard_id)
        if score is None:
            continue
        attributions += failure_attributor.attribute_dashboard(dash, score.findings)
        headline_traces.append(headline_trace.trace_headline(dash))
        objective_traces.append(objective_trace.trace_objective(dash))
        recommendation_traces += recommendation_trace.trace_all_recommendations(dash)
        driver_traces += driver_trace.trace_all_drivers(dash)
        forecast_traces += forecast_trace.trace_all_forecasts(dash)
        breakdown = confidence_trace.trace_confidence(dash)
        if breakdown is not None:
            confidence_breakdowns.append(breakdown)

    cascades = trace_graph.build_all_cascades(scores)

    result = {
        "dashboards": dashboards, "scores": scores, "attributions": attributions,
        "headlineTraces": headline_traces, "objectiveTraces": objective_traces,
        "recommendationTraces": recommendation_traces, "driverTraces": driver_traces,
        "forecastTraces": forecast_traces, "confidenceBreakdowns": confidence_breakdowns,
        "cascades": cascades,
    }
    if report_dir:
        report_generator.generate_all_reports(
            report_dir, dashboards=dashboards, scores=scores, attributions=attributions,
            headline_traces=headline_traces, recommendation_traces=recommendation_traces,
            cascades=cascades, confidence_breakdowns=confidence_breakdowns)
    return result
