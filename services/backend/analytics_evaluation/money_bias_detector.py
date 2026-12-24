"""
Phase 70, Step 4 — Money Bias Detector.

Detects the specific pattern the mission names: the largest revenue/cost/financial KPI always
becomes the headline, regardless of whether ratio/rate KPIs (a business-relevance signal) were
also available. Reuses ``headline_evaluator``'s own headline-to-KPI resolution rather than a
second lookup, so this detector can never disagree with the headline evaluator about which KPI the
headline actually names.
"""
from __future__ import annotations

from .headline_evaluator import _headline_kpi, _is_money_kpi, _is_ratio_kpi
from .models import Finding, ParsedDashboard

# Money Bias score per dashboard: 100 = headline is a money KPI AND a ratio alternative existed
# (a clear bias); 60 = headline is a money KPI with no ratio alternative on the dashboard (money by
# default, not necessarily by bias — a softer signal); 0 = headline is not money-like.
SCORE_CLEAR_BIAS = 100.0
SCORE_MONEY_DEFAULT = 60.0
BIAS_THRESHOLD = 60.0


def money_bias_score(dash: ParsedDashboard) -> float:
    kpi = _headline_kpi(dash)
    if kpi is None or not _is_money_kpi(kpi):
        return 0.0
    ratio_kpis = [k for k in dash.kpis if _is_ratio_kpi(k)]
    return SCORE_CLEAR_BIAS if ratio_kpis else SCORE_MONEY_DEFAULT


def platform_money_bias(dashboards: list[ParsedDashboard]) -> dict:
    """Platform-wide Money Bias % (Step 4/10) — the share of dashboards whose headline is money-
    dominated (score >= threshold)."""
    if not dashboards:
        return {"moneyBiasPct": 0.0, "biasedCount": 0, "total": 0, "biasedDashboards": []}
    scored = [(d, money_bias_score(d)) for d in dashboards]
    biased = [d for d, s in scored if s >= BIAS_THRESHOLD]
    return {
        "moneyBiasPct": 100.0 * len(biased) / len(dashboards),
        "biasedCount": len(biased),
        "total": len(dashboards),
        "biasedDashboards": [d.dashboard_id for d in biased],
    }


def findings_for(dash: ParsedDashboard) -> list[Finding]:
    """A standalone F002 finding for benchmark-level aggregation (the same evidence
    ``headline_evaluator`` already emits inline — reused here so ``benchmark.py`` can report Money
    Bias without re-deriving headline quality)."""
    score = money_bias_score(dash)
    if score < BIAS_THRESHOLD:
        return []
    kpi = _headline_kpi(dash)
    return [Finding("F002", "high", dash.dashboard_id,
                     f"Headline '{dash.headline}' is money-dominated (KPI: {kpi.metric if kpi else '?'}).")]
