"""
Phase 70, Step 9 — Executive Quality Score.

Combines every evaluator's per-dashboard result into the 10 named dimensions the mission specifies
plus an overall 0-100 score. A dimension whose underlying evaluator returned "n/a" (nothing to
evaluate — e.g. no forecast rendered) gets a NEUTRAL default (50.0), clearly documented — never
silently treated as a failure or a pass, and never excluded from the average (excluding it would
let dashboards with the least content score artificially high).
"""
from __future__ import annotations

from . import (
    business_objective_evaluator, confidence_evaluator, driver_evaluator, duplication_evaluator,
    forecast_evaluator, headline_evaluator, metric_selection_evaluator, recommendation_evaluator,
)
from .models import DashboardScore, ParsedDashboard

NEUTRAL_DEFAULT = 50.0
_HEADLINE_SCORE = {"Excellent": 100.0, "Good": 75.0, "Weak": 40.0, "Incorrect": 10.0}


def score_dashboard(dash: ParsedDashboard) -> DashboardScore:
    findings = []

    quality, hf = headline_evaluator.evaluate_headline(dash)
    findings += hf
    headline_score = _HEADLINE_SCORE[quality]

    obj_pct, of = business_objective_evaluator.evaluate_business_objectives(dash)
    findings += of
    driver_pct, df = driver_evaluator.evaluate_drivers(dash)
    findings += df
    rec_pct, rf = recommendation_evaluator.evaluate_recommendations(dash)
    findings += rf
    forecast_pct, ff = forecast_evaluator.evaluate_forecasts(dash)
    findings += ff
    conf_pct, cf = confidence_evaluator.evaluate_confidence(dash)
    findings += cf
    dup_pct, dupf = duplication_evaluator.evaluate_duplication(dash)
    findings += dupf
    money_share, msf = metric_selection_evaluator.evaluate_metric_selection(dash)
    findings += msf

    money_bias_findings = [f for f in findings if f.code == "F002"]
    business_relevance = obj_pct if obj_pct is not None else (100.0 if not money_bias_findings else 20.0)
    if money_share is not None and money_share > 0.6:
        business_relevance = min(business_relevance, 100.0 - 50.0 * money_share)
    executive_readability = max(0.0, 100.0 - dup_pct) if dup_pct else (
        40.0 if any(f.code == "F020" for f in findings) else 100.0)
    if any(f.code == "F012" for f in findings):
        executive_readability = min(executive_readability, 60.0)
    plausibility_penalty = 15.0 * sum(1 for f in findings if f.code in ("F013", "F014", "F015"))
    business_plausibility_score = max(0.0, 100.0 - plausibility_penalty)

    dims = {
        "headline_quality": headline_score,
        "business_relevance": business_relevance,
        "objective_alignment": obj_pct if obj_pct is not None else NEUTRAL_DEFAULT,
        "recommendation_quality": rec_pct if rec_pct is not None else NEUTRAL_DEFAULT,
        "driver_quality": driver_pct if driver_pct is not None else NEUTRAL_DEFAULT,
        "forecast_quality": forecast_pct if forecast_pct is not None else NEUTRAL_DEFAULT,
        "executive_readability": executive_readability,
        "knowledge_pack_usage": obj_pct if obj_pct is not None else NEUTRAL_DEFAULT,
        "confidence_reliability": conf_pct if conf_pct is not None else NEUTRAL_DEFAULT,
        "business_plausibility": business_plausibility_score,
    }
    overall = sum(dims.values()) / len(dims)
    return DashboardScore(dashboard_id=dash.dashboard_id, domain=dash.domain,
                           dimension_scores=dims, overall=overall, findings=findings)


def score_all(dashboards: list[ParsedDashboard]) -> list[DashboardScore]:
    return [score_dashboard(d) for d in dashboards]
