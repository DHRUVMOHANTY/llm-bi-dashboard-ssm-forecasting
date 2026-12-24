"""
Phase 70 — Analytics Evaluation & Benchmarking Framework.

Measures the quality of the analytics engine using every dashboard already generated in the
workspace (``data/dashboards/*.json``) — no new reasoning, no UI changes, no LLM. Everything
deterministic: keyword/format/structural checks over the shipped schema JSON, aggregated into a
0-100 executive score per dashboard and a platform-wide benchmark.

Entry point: :func:`run_evaluation`.
"""
from __future__ import annotations

from . import benchmark, dashboard_loader, dashboard_parser, domain_bias_detector, report_generator, scorecard
from .models import DashboardScore, ParsedDashboard

__all__ = ["run_evaluation", "DashboardScore", "ParsedDashboard"]


async def run_evaluation(*, fill_missing_domains: bool = True, report_dir: str | None = None) -> dict:
    """Full Steps 1-12 pipeline. Returns the computed data; writes reports when ``report_dir`` is given."""
    raw_files, fresh_names = await dashboard_loader.load_registry(fill_missing_domains=fill_missing_domains)
    dashboards = dashboard_parser.load_parsed_dashboards(raw_files, fresh_names)

    scores = scorecard.score_all(dashboards)
    bench = benchmark.compute_benchmark(dashboards, scores)
    issues = benchmark.rank_systemic_issues(scores)
    dom_bias = domain_bias_detector.detect_domain_bias(dashboards)

    result = {
        "dashboards": dashboards, "scores": scores, "benchmark": bench,
        "systemicIssues": issues, "domainBias": dom_bias,
    }
    if report_dir:
        report_generator.generate_all_reports(
            report_dir, dashboards=dashboards, scores=scores, benchmark=bench,
            systemic_issues=issues, domain_bias=dom_bias)
    return result
