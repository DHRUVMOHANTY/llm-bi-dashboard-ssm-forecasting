"""
Phase 70, Step 5 — Headline Quality.

Assigns Excellent/Good/Weak/Incorrect from signals already present in the rendered schema: whether
the headline names a generic, metric-less templated phrase (F020); whether the headline's own KPI
is a currency/count measure while ratio/rate KPIs were available on the SAME dashboard (F002 money
bias, F018 magnitude-only selection); whether the headline names a ratio/rate concept at all.
"""
from __future__ import annotations

from ._lexicon import is_generic_headline, is_money_like, is_ratio_like
from .models import Finding, KPIRecord, ParsedDashboard

EXCELLENT, GOOD, WEAK, INCORRECT = "Excellent", "Good", "Weak", "Incorrect"


def _headline_kpi(dash: ParsedDashboard) -> KPIRecord | None:
    headline_low = (dash.headline or "").lower()
    if not headline_low:
        return None
    best = None
    for kpi in dash.kpis:
        name = (kpi.metric or "").lower()
        if name and name in headline_low:
            if best is None or len(name) > len(best.metric or ""):
                best = kpi
    return best


def _is_money_kpi(kpi: KPIRecord) -> bool:
    return kpi.format == "currency" or (kpi.format not in ("percent",) and is_money_like(kpi.metric))


def _is_ratio_kpi(kpi: KPIRecord) -> bool:
    return kpi.format == "percent" or is_ratio_like(kpi.metric)


def evaluate_headline(dash: ParsedDashboard) -> tuple[str, list[Finding]]:
    findings: list[Finding] = []
    headline = dash.headline

    if not headline:
        return INCORRECT, [Finding("F001", "high", dash.dashboard_id, "No headline is present on this dashboard.")]

    quality = GOOD
    ratio_kpis = [k for k in dash.kpis if _is_ratio_kpi(k)]
    kpi = _headline_kpi(dash)

    # Evaluator Validation Sprint, Step 5/9 — ``is_generic_headline`` pattern-matches the
    # ARCHETYPE'S fixed grammatical template ("{metric} Has Plateaued"), which is present in every
    # headline that archetype ever produces, whether ``{metric}`` was filled with a real, specific
    # KPI ("Maintenance Cost Has Plateaued" — a fine, specific headline) or a generic domain noun
    # ("Sales Has Plateaued" reused across unrelated domains — genuinely generic). Flagging on the
    # template phrase ALONE made F020 fire identically on both, which is why this benchmark
    # dimension could not detect a real Sprint-1 fix that made the {metric} slot honest again — the
    # confirmed root cause of "Headline Accuracy stayed flat despite a verified production fix."
    # ``kpi`` (a real KPI tile the headline text actually resolves to) is the correct signal for
    # "names a specific business concept" — only flag generic when NOTHING on the dashboard
    # resolves, which is exactly the un-fillable-template case ("The Business Is Standing Still",
    # "Current Business Structure").
    if is_generic_headline(headline) and kpi is None:
        findings.append(Finding("F020", "medium", dash.dashboard_id,
                                 f"Headline \"{headline}\" is a generic templated phrase naming no "
                                 f"specific business concept."))
        quality = WEAK

    if kpi is not None:
        if _is_money_kpi(kpi) and ratio_kpis:
            findings.append(Finding(
                "F002", "high", dash.dashboard_id,
                f"Headline names {kpi.metric!r} (a currency/absolute measure), but "
                f"{len(ratio_kpis)} ratio/rate KPI(s) were available on the same dashboard: "
                f"{', '.join(k.metric for k in ratio_kpis[:3])}."))
            findings.append(Finding(
                "F018", "high", dash.dashboard_id,
                f"Headline metric {kpi.metric!r} appears selected by absolute magnitude/currency "
                f"format rather than business ratio relevance."))
            quality = INCORRECT
        elif _is_ratio_kpi(kpi) and quality != WEAK:
            quality = EXCELLENT

    return quality, findings
