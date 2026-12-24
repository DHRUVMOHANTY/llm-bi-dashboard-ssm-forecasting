"""
Phase 70 — Metric Selection Evaluator: F018 (magnitude-only selection) and F012 (over-focus on one
KPI) evaluated across EVERY KPI tile and every driver/risk/recommendation reference, not just the
headline (``headline_evaluator`` already covers the headline specifically).
"""
from __future__ import annotations

from collections import Counter

from ._lexicon import is_money_like, is_ratio_like
from .models import Finding, KPIRecord, ParsedDashboard

_OVERFOCUS_SHARE = 0.7
_OVERFOCUS_MIN_REFS = 3
_MONEY_SHARE_FLAG = 0.6


def _is_money_kpi(kpi: KPIRecord) -> bool:
    return kpi.format == "currency" or (kpi.format not in ("percent",) and is_money_like(kpi.metric))


def _is_ratio_kpi(kpi: KPIRecord) -> bool:
    return kpi.format == "percent" or is_ratio_like(kpi.metric)


def evaluate_metric_selection(dash: ParsedDashboard) -> tuple[float | None, list[Finding]]:
    """(money_kpi_share or None, findings). None when the dashboard has no KPI tiles at all."""
    findings: list[Finding] = []

    if dash.kpis:
        money = sum(1 for k in dash.kpis if _is_money_kpi(k))
        ratio = sum(1 for k in dash.kpis if _is_ratio_kpi(k))
        total = len(dash.kpis)
        money_share = money / total
        if money_share > _MONEY_SHARE_FLAG and ratio > 0:
            findings.append(Finding(
                "F018", "medium", dash.dashboard_id,
                f"{money}/{total} KPI tiles are currency/absolute-value while {ratio} ratio "
                f"KPI(s) exist on the same dashboard — skews toward absolute magnitude."))
    else:
        money_share = None

    refs = [dash.headline] + [d.metric for d in dash.drivers] + [r.metric for r in dash.risks] \
        + [r.metric for r in dash.recommendations]
    refs = [r for r in refs if r]
    if len(refs) >= _OVERFOCUS_MIN_REFS:
        top_metric, top_count = Counter(refs).most_common(1)[0]
        if top_count / len(refs) > _OVERFOCUS_SHARE:
            findings.append(Finding(
                "F012", "medium", dash.dashboard_id,
                f"'{top_metric}' accounts for {top_count}/{len(refs)} of this dashboard's headline/"
                f"driver/risk/recommendation references — over-focused on a single KPI."))

    return money_share, findings
