"""Phase 71 — Reports. Pure formatting over already-computed data; no new analysis."""
from __future__ import annotations

import os
from collections import Counter, defaultdict

from analytics_evaluation.models import DashboardScore, FAILURE_CODES, ParsedDashboard

from .cause_ranker import cluster_failures, module_impact, priority_matrix, rule_impact
from .models import Attribution, CascadeChain, ConfidenceBreakdown, DecisionTrace


def _write(out_dir: str, name: str, content: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
        f.write(content)


def generate_all_reports(out_dir: str, *, dashboards: list[ParsedDashboard],
                          scores: list[DashboardScore], attributions: list[Attribution],
                          headline_traces: list[DecisionTrace],
                          recommendation_traces: list[DecisionTrace],
                          cascades: list[CascadeChain],
                          confidence_breakdowns: list[ConfidenceBreakdown]) -> list[str]:
    n = len(dashboards)
    written = []
    written.append(_gen_failure_root_cause(out_dir, attributions, n))
    written.append(_gen_module_impact(out_dir, attributions, n))
    written.append(_gen_rule_impact(out_dir, attributions))
    written.append(_gen_cascade(out_dir, cascades, n))
    written.append(_gen_headline_trace(out_dir, headline_traces))
    written.append(_gen_recommendation_trace(out_dir, recommendation_traces))
    written.append(_gen_root_cause_matrix(out_dir, attributions))
    written.append(_gen_priority_fix_matrix(out_dir, attributions, n))
    written.append(_gen_phase71_report(out_dir, dashboards, scores, attributions, cascades))
    return written


def _gen_failure_root_cause(out_dir: str, attributions: list[Attribution], n: int) -> str:
    clusters = cluster_failures(attributions)
    sections = []
    for code in sorted(clusters, key=lambda c: -sum(clusters[c].values())):
        total = sum(clusters[code].values())
        rule_lines = "\n".join(f"  - {rule}: {count} dashboard(s)" for rule, count in clusters[code].most_common())
        sections.append(f"### {code} — {FAILURE_CODES.get(code, code)} ({total} instance(s))\n{rule_lines}")
    content = "# Failure Root Cause Report — Phase 71, Step 2/4\n\n" \
              f"Every failure code Phase 70 found, clustered by the deterministic RULE responsible " \
              f"(Step 4 — \"instead of 23 wrong headlines, discover N caused by rule X\").\n\n" \
              + "\n\n".join(sections)
    _write(out_dir, "FAILURE_ROOT_CAUSE_REPORT.md", content)
    return "FAILURE_ROOT_CAUSE_REPORT.md"


def _gen_module_impact(out_dir: str, attributions: list[Attribution], n: int) -> str:
    impacts = module_impact(attributions, n)
    rows = "\n".join(
        f"| {m.module} | {len(m.dashboard_ids)} | {100.0 * len(m.dashboard_ids) / n:.0f}% | "
        f"{', '.join(sorted(m.codes))} |"
        for m in impacts
    )
    content = f"""# Module Impact Report — Phase 71, Step 5

Modules ranked by how many of the {n} evaluated dashboards they caused at least one failure in.

| Module | Dashboards Affected | % of Corpus | Failure Codes |
|---|---|---|---|
{rows}
"""
    _write(out_dir, "MODULE_IMPACT_REPORT.md", content)
    return "MODULE_IMPACT_REPORT.md"


def _gen_rule_impact(out_dir: str, attributions: list[Attribution]) -> str:
    rules = rule_impact(attributions)
    rows = "\n".join(
        f"| {r.rule} | {r.module} | {len(r.dashboard_ids)} |" for r in rules
    )
    content = f"""# Rule Impact Report — Phase 71, Step 6

Deterministic rules ranked by how many dashboards they caused a failure in.

| Rule | Module | Dashboards Affected |
|---|---|---|
{rows}
"""
    _write(out_dir, "RULE_IMPACT_REPORT.md", content)
    return "RULE_IMPACT_REPORT.md"


def _gen_cascade(out_dir: str, cascades: list[CascadeChain], n: int) -> str:
    if cascades:
        avg_depth = sum(c.depth for c in cascades) / len(cascades)
    else:
        avg_depth = 0.0
    rows = "\n".join(f"| {c.dashboard_id} | {' -> '.join(c.chain)} | {c.depth} |"
                     for c in sorted(cascades, key=lambda c: -c.depth)[:40])
    content = f"""# Failure Cascade Report — Phase 71, Step 7

{len(cascades)} of {n} dashboards ({100.0 * len(cascades) / n if n else 0:.0f}%) show a failure
cascading across more than one build stage (Headline -> Drivers -> Recommendation -> Forecast ->
Narrative). Average cascade depth: **{avg_depth:.1f}** stages.

| Dashboard | Chain (upstream -> downstream) | Depth |
|---|---|---|
{rows}
"""
    _write(out_dir, "FAILURE_CASCADE_REPORT.md", content)
    return "FAILURE_CASCADE_REPORT.md"


def _gen_headline_trace(out_dir: str, traces: list[DecisionTrace]) -> str:
    live = [t for t in traces if t.live_verified]
    sample = live[:15] if live else traces[:15]
    blocks = []
    for t in sample:
        step_lines = "\n".join(f"  - **{s.stage}**: {s.description} — `{s.value}`" for s in t.steps)
        blocks.append(f"### {t.dashboard_id} (live-verified: {t.live_verified})\n{step_lines}")
    content = f"""# Headline Trace Report — Phase 71, Step 1/3

{len(live)} of {len(traces)} headline traces were LIVE-VERIFIED against a real, on-disk Knowledge
Pack (authored `importance`/`concept_role` per candidate KPI, not asserted). Up to 15 shown below,
live-verified ones first.

{chr(10).join(blocks)}
"""
    _write(out_dir, "HEADLINE_TRACE_REPORT.md", content)
    return "HEADLINE_TRACE_REPORT.md"


def _gen_recommendation_trace(out_dir: str, traces: list[DecisionTrace]) -> str:
    failing = [t for t in traces if any(s.stage == "verdict" and s.value != "yes" for s in t.steps)]
    sample = failing[:15]
    blocks = []
    for t in sample:
        step_lines = "\n".join(f"  - **{s.stage}**: {s.description} — `{s.value}`" for s in t.steps)
        blocks.append(f"### {t.dashboard_id} — {t.subject}\n{step_lines}")
    content = f"""# Recommendation Trace Report — Phase 71

{len(failing)} of {len(traces)} recommendation traces failed the supported-and-actionable verdict.
Up to 15 shown below.

{chr(10).join(blocks)}
"""
    _write(out_dir, "RECOMMENDATION_TRACE_REPORT.md", content)
    return "RECOMMENDATION_TRACE_REPORT.md"


def _gen_root_cause_matrix(out_dir: str, attributions: list[Attribution]) -> str:
    matrix: dict[str, Counter] = defaultdict(Counter)
    for a in attributions:
        matrix[a.module][a.code] += 1
    codes = sorted({a.code for a in attributions})
    header = " | ".join(codes)
    rows = []
    for module in sorted(matrix, key=lambda m: -sum(matrix[m].values())):
        cells = " | ".join(str(matrix[module].get(c, 0) or "") for c in codes)
        rows.append(f"| {module} | {cells} |")
    content = f"""# Root Cause Matrix — Phase 71, Step 3

Modules (rows) x failure codes (columns) — cell = instance count. Read a row to see everything one
module is responsible for; read a column to see every module that can produce a given failure code.

| Module | {header} |
|---|{"---|" * len(codes)}
{chr(10).join(rows)}
"""
    _write(out_dir, "ROOT_CAUSE_MATRIX.md", content)
    return "ROOT_CAUSE_MATRIX.md"


def _gen_priority_fix_matrix(out_dir: str, attributions: list[Attribution], n: int) -> str:
    repairs = priority_matrix(attributions)
    rows = "\n".join(
        f"| {i + 1} | {r.repair} | {r.module} | {', '.join(sorted(r.codes))} | "
        f"{len(r.dashboard_ids)} ({100.0 * len(r.dashboard_ids) / n:.0f}%) |"
        for i, r in enumerate(repairs)
    )
    content = f"""# Priority Fix Matrix — Phase 71, Step 11/12

Repairs ranked by how many DISTINCT dashboards each would improve if applied — never a
single-dashboard fix. Fixing rank #1 alone improves every dashboard listed in its own count,
simultaneously.

| Rank | Repair | Module | Fixes Codes | Dashboards Fixed |
|---|---|---|---|---|
{rows}
"""
    _write(out_dir, "PRIORITY_FIX_MATRIX.md", content)
    return "PRIORITY_FIX_MATRIX.md"


def _gen_phase71_report(out_dir: str, dashboards: list[ParsedDashboard], scores: list[DashboardScore],
                         attributions: list[Attribution], cascades: list[CascadeChain]) -> str:
    n = len(dashboards)
    impacts = module_impact(attributions, n)
    top_modules = impacts[:6]
    repairs = priority_matrix(attributions)
    top_repairs = repairs[:5]
    module_lines = "\n".join(
        f"- {m.module}: {len(m.dashboard_ids)} dashboards ({100.0 * len(m.dashboard_ids) / n:.0f}%)"
        for m in top_modules)
    repair_lines = "\n".join(
        f"{i + 1}. {r.repair} — fixes {len(r.dashboard_ids)} dashboards"
        for i, r in enumerate(top_repairs))
    content = f"""# Phase 71 — Failure Attribution & Root Cause Analysis Engine: master report

## What was built

``analytics_root_cause/`` (11 modules) — a deterministic attribution layer over Phase 70's own
findings. For every one of the {len(attributions)} findings Phase 70 detected across {n}
dashboards, this phase answers: which module produced it, which deterministic rule inside that
module, and what repair would fix it — using architectural facts this session already built,
audited, or fixed (v2.0's KPI-ranking root cause, Phase 69's causal graph/objective engine, Phase
70's own evaluators), not a guess and not an LLM.

## Biggest root causes (by dashboards affected)

{module_lines}

## Top priority fixes (Step 12 — fix the SYSTEM, not one dashboard)

{repair_lines}

## Failure cascades

{len(cascades)} of {n} dashboards show a failure propagating across more than one build stage —
see `FAILURE_CASCADE_REPORT.md` for the full list and average depth.

## Deliverables

`FAILURE_ROOT_CAUSE_REPORT.md`, `MODULE_IMPACT_REPORT.md`, `RULE_IMPACT_REPORT.md`,
`FAILURE_CASCADE_REPORT.md`, `HEADLINE_TRACE_REPORT.md`, `RECOMMENDATION_TRACE_REPORT.md`,
`ROOT_CAUSE_MATRIX.md`, `PRIORITY_FIX_MATRIX.md`, this file.

## Scope discipline

No UI changes, no LLM, no new reasoning, no new dashboard components — every attribution is a
static architectural fact or arithmetic over Phase 70's own already-computed numbers. This phase
diagnoses; it does not remediate.
"""
    _write(out_dir, "PHASE_71_REPORT.md", content)
    return "PHASE_71_REPORT.md"
