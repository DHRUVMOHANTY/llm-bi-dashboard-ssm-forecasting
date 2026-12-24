"""
Phase 70 — Domain Bias Detector.

Cross-dashboard aggregate: (1) does Money Bias skew toward specific domains, or is it systemic
across all of them; (2) is the SAME generic headline literally reused verbatim across unrelated
domains — a direct, checkable signal that the narrative layer produced that phrasing without
consulting anything domain-specific (F017 Knowledge Pack ignored).
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .models import Finding, ParsedDashboard
from .money_bias_detector import money_bias_score

_REUSE_THRESHOLD = 3   # a headline appearing this many times, across >1 domain, is flagged


def domain_money_bias_averages(dashboards: list[ParsedDashboard]) -> dict[str, float]:
    by_domain: dict[str, list[float]] = defaultdict(list)
    for d in dashboards:
        by_domain[d.domain].append(money_bias_score(d))
    return {dom: sum(v) / len(v) for dom, v in by_domain.items() if v}


def detect_cross_domain_headline_reuse(dashboards: list[ParsedDashboard]) -> tuple[dict[str, int], list[Finding]]:
    headline_counts = Counter(d.headline for d in dashboards if d.headline)
    findings: list[Finding] = []
    reused: dict[str, int] = {}
    for headline, count in headline_counts.items():
        if count < _REUSE_THRESHOLD:
            continue
        domains = sorted({d.domain for d in dashboards if d.headline == headline})
        if len(domains) <= 1:
            continue
        reused[headline] = count
        findings.append(Finding(
            "F017", "medium", "platform",
            f"Headline \"{headline}\" is reused verbatim across {len(domains)} different domains "
            f"({', '.join(domains)}) in {count} dashboards — the narrative layer produced this "
            f"phrasing without any domain-specific business concept."))
    return reused, findings


def detect_domain_bias(dashboards: list[ParsedDashboard]) -> dict:
    reused_headlines, headline_findings = detect_cross_domain_headline_reuse(dashboards)
    return {
        "domainMoneyBiasAverages": domain_money_bias_averages(dashboards),
        "reusedHeadlines": reused_headlines,
        "findings": headline_findings,
    }
