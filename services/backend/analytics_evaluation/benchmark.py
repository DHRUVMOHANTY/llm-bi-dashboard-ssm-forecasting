"""
Phase 70, Step 10/11 — Global Benchmark & Top Systemic Issues.

Pure aggregation over already-computed :class:`~.models.DashboardScore` and
:class:`~.models.ParsedDashboard` objects — no new evaluation logic.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .models import FAILURE_CODES, DashboardScore, ParsedDashboard
from .money_bias_detector import platform_money_bias

_PASS_THRESHOLD = 75.0


def compute_benchmark(dashboards: list[ParsedDashboard], scores: list[DashboardScore]) -> dict:
    n = len(scores)
    if n == 0:
        return {"dashboardsEvaluated": 0}

    def pct_at_or_above(dim: str, threshold: float = _PASS_THRESHOLD) -> float:
        return 100.0 * sum(1 for s in scores if s.dimension_scores.get(dim, 0) >= threshold) / n

    def avg(dim: str) -> float:
        return sum(s.dimension_scores.get(dim, 0) for s in scores) / n

    money_bias = platform_money_bias(dashboards)
    duplicate_pct = 100.0 * sum(1 for s in scores if any(f.code in ("F004", "F019") for f in s.findings)) / n

    return {
        "dashboardsEvaluated": n,
        "headlineAccuracyPct": round(pct_at_or_above("headline_quality"), 1),
        "objectiveAlignmentPct": round(avg("objective_alignment"), 1),
        "moneyBiasPct": round(money_bias["moneyBiasPct"], 1),
        "recommendationValidityPct": round(avg("recommendation_quality"), 1),
        "duplicateNarrativesPct": round(duplicate_pct, 1),
        "forecastQualityPct": round(avg("forecast_quality"), 1),
        "confidenceReliabilityPct": round(avg("confidence_reliability"), 1),
        "executiveReadinessPct": round(sum(s.overall for s in scores) / n, 1),
        "moneyBiasDetail": money_bias,
        "domainsCovered": sorted({d.domain for d in dashboards}),
        "freshlyGenerated": sorted(d.dashboard_id for d in dashboards if d.generated_fresh),
    }


def rank_systemic_issues(scores: list[DashboardScore], *, top_n: int = 10) -> list[dict]:
    code_counter: Counter = Counter()
    code_dashboards: dict[str, set] = defaultdict(set)
    for s in scores:
        codes_this_dash = {f.code for f in s.findings}
        for c in codes_this_dash:
            code_counter[c] += 1
            code_dashboards[c].add(s.dashboard_id)

    ranked = sorted(code_counter.items(), key=lambda kv: (-kv[1], kv[0]))
    return [
        {"rank": i + 1, "code": code, "label": FAILURE_CODES.get(code, code), "count": count,
         "dashboards": sorted(code_dashboards[code])}
        for i, (code, count) in enumerate(ranked[:top_n])
    ]
