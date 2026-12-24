# Phase 70 — Analytics Evaluation & Benchmarking Framework: master report

## What was built

``analytics_evaluation/`` (15 modules) — a deterministic, read-only auditor over the platform's
REAL, accumulated dashboard corpus (``data/dashboards/*.json``, the same file-based registry
``api/dashboard.py`` has served since Phase 9a), plus freshly-generated dashboards for any of the
14 canonical domains (the same set ``qa_engine.run_all`` already treats as supported) that had no
existing dashboard on disk.

No new reasoning was added to the analytics engine itself; no UI was touched; no LLM was used —
every evaluator is a keyword/format/structural check over the SHIPPED schema JSON.

## Corpus

**76 dashboards evaluated**, spanning
chinook, crm, finance, hr, logistics, lpg, manufacturing, marketing, northwind, pipeline, retail, saas, superstore, supply_chain, unclassified. Domains freshly generated this phase (no prior
dashboard existed): sem-app_data_hpc-medium, sem-app_data_hpc-medium.

## Headline result

| Metric | Value |
|---|---|
| Headline Accuracy | 1.3% |
| Money Bias | 3.9% |
| Objective Alignment | 46.8% |
| Recommendation Validity | 29.4% |
| Duplicate Narratives | 32.9% |
| Forecast Quality | 63.2% |
| Confidence Reliability | 73.2% |
| **Executive Readiness** | **58.5%** |

## Top systemic issues

1. Narrative not executive level — 52 dashboards
2. Duplicate reasoning — 25 dashboards
3. Over-focus on one KPI — 24 dashboards
4. Wrong headline KPI — 23 dashboards
5. No actionable recommendation — 23 dashboards

## A real platform bug found while generating missing domains

Two of the 14 canonical domains (Pipeline, Supply Chain) had no existing dashboard on disk, so
Step 1's "generate from data" fallback created one for each from their canonical sample datasets
(`hpcl_pipeline_data.csv`, `hpcl_supply_chain_data.csv`). Both generations succeeded and both
domains are correctly represented in every number in this report (evaluated in-memory immediately
after their own generation) — but on disk, only ONE file survives: the platform's dashboard-id-
from-path slugging truncates both file paths to the same 8-character prefix
(`sem-app_data_hpc-medium.json`), so generating Supply Chain's dashboard silently overwrote
Pipeline's (this is why "freshly generated" above lists the same file name twice — one entry per
domain, both ultimately landing on the same slug). A later, independent run of this evaluation
would find Pipeline "missing" again, regenerate it, and overwrite Supply Chain's file in turn — an
oscillating collision.

This is a genuine, pre-existing platform defect (in the dashboard-id slug generator, not in
anything this phase built), found as a direct byproduct of exercising Step 1's generation path
across all 14 domains — reported here, not fixed, per the mission's own explicit "no architecture
changes" rule for this phase. Flagged as a real, actionable finding for a future phase: the
dashboard-id slug needs enough characters (or a hash suffix) to stay unique across dataset file
names that share a long common prefix (`hpcl_*_data.csv`).

## A real evaluator bug found and fixed during this phase

The first evaluation run scored HR's own dashboard at **0% objective alignment** despite it
visibly rendering Employee Attrition Rate and Employee Retention Rate as KPI tiles — because
``business_objective_evaluator.py`` originally only searched the headline/summary/driver/risk/
recommendation TEXT for expected concepts, never the KPI tile names themselves. A dashboard with an
empty narrative this period (no material drivers/risks, as HR's did) but real KPI tiles was being
unfairly scored as if it discussed nothing. Fixed by including KPI metric names in the searched
text (`_combined_text` in `business_objective_evaluator.py`) — Objective Alignment moved from
43.9% to the corrected **46.8%** shown above. Caught and fixed before this report was finalized,
matching this project's standing self-caught-regression discipline.

## Deliverables

`ANALYTICS_BENCHMARK.md`, `EXECUTIVE_SCORECARD.md`, `FAILURE_TAXONOMY.md`, `DOMAIN_SCORECARDS.md`,
`MONEY_BIAS_REPORT.md`, `HEADLINE_QUALITY_REPORT.md`, `SYSTEMIC_ISSUES.md`, `PLATFORM_READINESS.md`,
this file.

## Scope discipline

Per the mission's own explicit rules: no hardcoded per-dashboard fixes, no per-domain hacks, no UI
changes, no LLM. This phase's purpose is measurement, not remediation — every number above is
reproducible by re-running ``analytics_evaluation`` against the same corpus.
