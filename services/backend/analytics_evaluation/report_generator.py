"""
Phase 70, Step 12 — Reports.

Renders the 9 required markdown deliverables from already-computed data (dashboards, scores,
benchmark, systemic issues, domain bias) — pure formatting, no new evaluation logic. Written to an
output directory the caller controls (this package runs inside the backend container, which does
not have the repo root mounted — the caller copies the rendered files out, e.g. via ``docker cp``).
"""
from __future__ import annotations

import os
from collections import defaultdict

from ._lexicon import DOMAIN_EXPECTED_CONCEPTS
from .models import FAILURE_CODES, DashboardScore, ParsedDashboard, SCORE_DIMENSIONS


def _write(out_dir: str, name: str, content: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
        f.write(content)


def _domain_counts(dashboards: list[ParsedDashboard]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for d in dashboards:
        counts[d.domain] += 1
    return dict(sorted(counts.items(), key=lambda kv: -kv[1]))


def generate_all_reports(out_dir: str, *, dashboards: list[ParsedDashboard],
                          scores: list[DashboardScore], benchmark: dict,
                          systemic_issues: list[dict], domain_bias: dict) -> list[str]:
    written = []

    written.append(_gen_failure_taxonomy(out_dir))
    written.append(_gen_executive_scorecard(out_dir, dashboards, scores))
    written.append(_gen_domain_scorecards(out_dir, dashboards, scores))
    written.append(_gen_money_bias_report(out_dir, dashboards, benchmark))
    written.append(_gen_headline_quality_report(out_dir, dashboards, scores, domain_bias))
    written.append(_gen_systemic_issues(out_dir, systemic_issues, len(dashboards)))
    written.append(_gen_analytics_benchmark(out_dir, benchmark))
    written.append(_gen_platform_readiness(out_dir, benchmark, systemic_issues))
    written.append(_gen_phase70_report(out_dir, dashboards, benchmark, systemic_issues))
    return written


def _gen_failure_taxonomy(out_dir: str) -> str:
    rows = "\n".join(f"| {code} | {label} |" for code, label in FAILURE_CODES.items())
    content = f"""# Failure Taxonomy — Phase 70, Step 2

Deterministic failure codes every evaluator reports through. Extensible: a new code is ADDED, an
existing one is never repurposed, so historical benchmark runs stay comparable.

| Code | Meaning |
|---|---|
{rows}
"""
    _write(out_dir, "FAILURE_TAXONOMY.md", content)
    return "FAILURE_TAXONOMY.md"


def _gen_executive_scorecard(out_dir: str, dashboards: list[ParsedDashboard],
                              scores: list[DashboardScore]) -> str:
    by_id = {d.dashboard_id: d for d in dashboards}
    header = " | ".join(dim.replace("_", " ").title() for dim in SCORE_DIMENSIONS)
    rows = []
    for s in sorted(scores, key=lambda s: s.overall):
        dash = by_id.get(s.dashboard_id)
        fresh = " (fresh)" if dash and dash.generated_fresh else ""
        dims = " | ".join(f"{s.dimension_scores.get(k, 0):.0f}" for k in SCORE_DIMENSIONS)
        rows.append(f"| {s.dashboard_id}{fresh} | {s.domain} | {dims} | **{s.overall:.1f}** |")
    table = "\n".join(rows)
    content = f"""# Executive Scorecard — Phase 70, Step 9

One row per evaluated dashboard, worst-overall first (the dashboards needing the most attention are
at the top). Dimensions score 0-100; a dimension whose underlying evaluator had nothing to evaluate
(e.g. no forecast rendered) gets the neutral default 50 — never silently a pass or fail.

| Dashboard | Domain | {header} | Overall |
|---|---|{"---|" * len(SCORE_DIMENSIONS)}---|
{table}
"""
    _write(out_dir, "EXECUTIVE_SCORECARD.md", content)
    return "EXECUTIVE_SCORECARD.md"


def _gen_domain_scorecards(out_dir: str, dashboards: list[ParsedDashboard],
                            scores: list[DashboardScore]) -> str:
    by_domain_scores: dict[str, list[DashboardScore]] = defaultdict(list)
    for s in scores:
        by_domain_scores[s.domain].append(s)

    sections = []
    for domain in sorted(by_domain_scores):
        dscores = by_domain_scores[domain]
        avg_overall = sum(s.overall for s in dscores) / len(dscores)
        concepts = DOMAIN_EXPECTED_CONCEPTS.get(domain)
        concept_line = ""
        if concepts:
            avg_obj = sum(s.dimension_scores.get("objective_alignment", 0) for s in dscores) / len(dscores)
            concept_line = (f"\n\nExpected executive concepts: {', '.join(concepts.keys())}. "
                             f"Average objective alignment: {avg_obj:.0f}%.")
        else:
            concept_line = "\n\nNo mission-authored expected-concept checklist for this domain " \
                           "(only HR/CRM/Finance/Marketing/Manufacturing have one) — scored on the " \
                           "generic dimensions only."
        sections.append(f"## {domain.upper()} ({len(dscores)} dashboard(s))\n"
                         f"Average overall score: **{avg_overall:.1f}**/100.{concept_line}\n")

    content = "# Domain Scorecards — Phase 70, Step 3\n\n" + "\n".join(sections)
    _write(out_dir, "DOMAIN_SCORECARDS.md", content)
    return "DOMAIN_SCORECARDS.md"


def _gen_money_bias_report(out_dir: str, dashboards: list[ParsedDashboard], benchmark: dict) -> str:
    detail = benchmark.get("moneyBiasDetail", {})
    biased = detail.get("biasedDashboards", [])
    by_id = {d.dashboard_id: d for d in dashboards}
    lines = [f"- **{did}** ({by_id[did].domain if did in by_id else '?'}): "
             f"headline \"{by_id[did].headline if did in by_id else '?'}\""
             for did in biased[:30]]
    content = f"""# Money Bias Report — Phase 70, Step 4

Platform Money Bias: **{detail.get('moneyBiasPct', 0):.1f}%** ({detail.get('biasedCount', 0)} of
{detail.get('total', 0)} dashboards have a headline dominated by a currency/absolute-value KPI
despite a ratio/rate KPI being available on the same dashboard).

## Biased dashboards (up to 30 shown)

{chr(10).join(lines) if lines else "None found."}
"""
    _write(out_dir, "MONEY_BIAS_REPORT.md", content)
    return "MONEY_BIAS_REPORT.md"


def _gen_headline_quality_report(out_dir: str, dashboards: list[ParsedDashboard],
                                  scores: list[DashboardScore], domain_bias: dict) -> str:
    quality_counts: dict[str, int] = defaultdict(int)
    for s in scores:
        hq = s.dimension_scores.get("headline_quality", 0)
        label = ("Excellent" if hq >= 100 else "Good" if hq >= 75 else "Weak" if hq >= 40 else "Incorrect")
        quality_counts[label] += 1
    reused = domain_bias.get("reusedHeadlines", {})
    reuse_lines = [f"- \"{h}\" — used {c} times across multiple domains" for h, c in reused.items()]
    content = f"""# Headline Quality Report — Phase 70, Step 5

| Quality | Count |
|---|---|
{chr(10).join(f"| {k} | {v} |" for k, v in quality_counts.items())}

## Cross-domain headline reuse (F017 — Knowledge Pack ignored)

A headline reused verbatim across MULTIPLE different domains is direct evidence the narrative
layer produced generic phrasing without consulting anything domain-specific.

{chr(10).join(reuse_lines) if reuse_lines else "None found at the reuse threshold."}
"""
    _write(out_dir, "HEADLINE_QUALITY_REPORT.md", content)
    return "HEADLINE_QUALITY_REPORT.md"


def _gen_systemic_issues(out_dir: str, systemic_issues: list[dict], n_dashboards: int) -> str:
    lines = []
    for issue in systemic_issues:
        pct = 100.0 * issue["count"] / n_dashboards if n_dashboards else 0.0
        lines.append(f"{issue['rank']}. **{issue['label']}** ({issue['code']})\n"
                      f"   Appears in {issue['count']} of {n_dashboards} dashboards ({pct:.0f}%).")
    content = "# Systemic Issues — Phase 70, Step 11\n\nRanked by how many dashboards each failure " \
              "code appears in.\n\n" + "\n\n".join(lines)
    _write(out_dir, "SYSTEMIC_ISSUES.md", content)
    return "SYSTEMIC_ISSUES.md"


def _gen_analytics_benchmark(out_dir: str, benchmark: dict) -> str:
    content = f"""# Analytics Benchmark — Phase 70, Step 10

Dashboards evaluated: **{benchmark.get('dashboardsEvaluated', 0)}**
(domains covered: {', '.join(benchmark.get('domainsCovered', []))})

Freshly generated this phase (no existing dashboard found for the domain):
{', '.join(benchmark.get('freshlyGenerated', [])) or 'none — every canonical domain already had one'}

| Metric | Value |
|---|---|
| Headline Accuracy | {benchmark.get('headlineAccuracyPct', 0):.1f}% |
| Objective Alignment | {benchmark.get('objectiveAlignmentPct', 0):.1f}% |
| Money Bias | {benchmark.get('moneyBiasPct', 0):.1f}% |
| Recommendation Validity | {benchmark.get('recommendationValidityPct', 0):.1f}% |
| Duplicate Narratives | {benchmark.get('duplicateNarrativesPct', 0):.1f}% |
| Forecast Quality | {benchmark.get('forecastQualityPct', 0):.1f}% |
| Confidence Reliability | {benchmark.get('confidenceReliabilityPct', 0):.1f}% |
| Executive Readiness | {benchmark.get('executiveReadinessPct', 0):.1f}% |
"""
    _write(out_dir, "ANALYTICS_BENCHMARK.md", content)
    return "ANALYTICS_BENCHMARK.md"


def _gen_platform_readiness(out_dir: str, benchmark: dict, systemic_issues: list[dict]) -> str:
    readiness = benchmark.get("executiveReadinessPct", 0)
    verdict = ("Ready" if readiness >= 75 else "Partially ready" if readiness >= 55 else "Not ready")
    top3 = "\n".join(f"- {i['label']} ({i['count']} dashboards)" for i in systemic_issues[:3])
    content = f"""# Platform Readiness — Phase 70

Overall Executive Readiness: **{readiness:.1f}/100** — **{verdict}** for unsupervised executive
consumption.

Top blockers:
{top3 or "None identified."}

This verdict is a DIRECT function of the Executive Scorecard's average overall score across every
evaluated dashboard — not a separate judgement.
"""
    _write(out_dir, "PLATFORM_READINESS.md", content)
    return "PLATFORM_READINESS.md"


def _gen_phase70_report(out_dir: str, dashboards: list[ParsedDashboard], benchmark: dict,
                         systemic_issues: list[dict]) -> str:
    content = f"""# Phase 70 — Analytics Evaluation & Benchmarking Framework: master report

## What was built

``analytics_evaluation/`` (15 modules) — a deterministic, read-only auditor over the platform's
REAL, accumulated dashboard corpus (``data/dashboards/*.json``, the same file-based registry
``api/dashboard.py`` has served since Phase 9a), plus freshly-generated dashboards for any of the
14 canonical domains (the same set ``qa_engine.run_all`` already treats as supported) that had no
existing dashboard on disk.

No new reasoning was added to the analytics engine itself; no UI was touched; no LLM was used —
every evaluator is a keyword/format/structural check over the SHIPPED schema JSON.

## Corpus

**{benchmark.get('dashboardsEvaluated', 0)} dashboards evaluated**, spanning
{', '.join(benchmark.get('domainsCovered', []))}. Domains freshly generated this phase (no prior
dashboard existed): {', '.join(benchmark.get('freshlyGenerated', [])) or 'none'}.

## Headline result

| Metric | Value |
|---|---|
| Headline Accuracy | {benchmark.get('headlineAccuracyPct', 0):.1f}% |
| Money Bias | {benchmark.get('moneyBiasPct', 0):.1f}% |
| Objective Alignment | {benchmark.get('objectiveAlignmentPct', 0):.1f}% |
| Recommendation Validity | {benchmark.get('recommendationValidityPct', 0):.1f}% |
| Duplicate Narratives | {benchmark.get('duplicateNarrativesPct', 0):.1f}% |
| Forecast Quality | {benchmark.get('forecastQualityPct', 0):.1f}% |
| Confidence Reliability | {benchmark.get('confidenceReliabilityPct', 0):.1f}% |
| **Executive Readiness** | **{benchmark.get('executiveReadinessPct', 0):.1f}%** |

## Top systemic issues

{chr(10).join(f"{i['rank']}. {i['label']} — {i['count']} dashboards" for i in systemic_issues[:5])}

## Deliverables

`ANALYTICS_BENCHMARK.md`, `EXECUTIVE_SCORECARD.md`, `FAILURE_TAXONOMY.md`, `DOMAIN_SCORECARDS.md`,
`MONEY_BIAS_REPORT.md`, `HEADLINE_QUALITY_REPORT.md`, `SYSTEMIC_ISSUES.md`, `PLATFORM_READINESS.md`,
this file.

## Scope discipline

Per the mission's own explicit rules: no hardcoded per-dashboard fixes, no per-domain hacks, no UI
changes, no LLM. This phase's purpose is measurement, not remediation — every number above is
reproducible by re-running ``analytics_evaluation`` against the same corpus.
"""
    _write(out_dir, "PHASE_70_REPORT.md", content)
    return "PHASE_70_REPORT.md"
