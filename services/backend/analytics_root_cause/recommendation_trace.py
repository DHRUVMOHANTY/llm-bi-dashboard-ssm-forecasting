"""Phase 71 — Recommendation Decision Trace (F003/F011)."""
from __future__ import annotations

from analytics_evaluation.models import ParsedDashboard, RecommendationRecord

from .models import DecisionStep, DecisionTrace


def trace_recommendation(dash: ParsedDashboard, rec: RecommendationRecord) -> DecisionTrace:
    has_rationale = bool((rec.rationale or "").strip())
    has_support = bool(rec.supporting_drivers or rec.supporting_risks or rec.supporting_forecasts)
    has_action = bool((rec.action or "").strip())

    steps = (
        DecisionStep("evidence", "Rationale text", rec.rationale or "(none)"),
        DecisionStep("supporting_links",
                     "Supporting drivers/risks/forecasts",
                     ", ".join((*rec.supporting_drivers, *rec.supporting_risks, *rec.supporting_forecasts))
                     or "(none)"),
        DecisionStep("confidence", "Recommendation confidence",
                     f"{rec.confidence:.2f}" if rec.confidence is not None else "(none)"),
        DecisionStep("action", "Concrete action clause", rec.action or "(MISSING)"),
        DecisionStep("verdict", "Supported and actionable?",
                     "yes" if (has_rationale or has_support) and has_action else
                     ("unsupported" if not (has_rationale or has_support) else "not actionable")),
    )
    return DecisionTrace(dash.dashboard_id, f"recommendation:{rec.title}", steps, False)


def trace_all_recommendations(dash: ParsedDashboard) -> list[DecisionTrace]:
    return [trace_recommendation(dash, r) for r in dash.recommendations]
