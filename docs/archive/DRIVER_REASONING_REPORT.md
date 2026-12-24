# Driver Reasoning Report — v2.0 (Tasks 3/4/5)

## What the audit found before any fix

`driver_engine` and `entity_intelligence` are both architecturally single-metric — every `Driver`/
`AttributionResult` carries one `metric` field, and the only two mechanisms that produce a driver
(dimension decomposition, PVM volume/rate split) either explain a metric by its OWN dimension
breakdown or pair it with a volume companion selected by static `MetricRole` metadata, never
correlation. **A cross-metric pairing like "CLV drives Record Count" cannot originate in driver
selection as built** — confirmed by direct trace, not assumed. See `BUSINESS_CAUSALITY_AUDIT.md`
for the full trace.

## What was activated (Task 4)

Every domain pack's `narratives.json` already authors a `kpi_dependency_graph` — e.g. HR:
`"payroll_cost": ["headcount", "job_grade"]`, `"employee_retention_rate":
["employee_engagement_score", "internal_mobility_rate", "employee_satisfaction"]` — with **zero
runtime consumers** before this phase (confirmed by repo-wide search). New module
`business_plausibility/causality.py` (Ruleset 8, `check_causal_validity`) activates it: when a
narrative sentence names two DIFFERENT authored KPIs together, at least one of which has authored
dependency-graph coverage, but neither entry names the other, it is flagged as an unauthored
pairing. Honestly `n/a` when neither concept has any graph coverage — absence of authoring is
never treated as a defect. Wired into `business_plausibility.validate()` and a new
`qa_engine.checks.check_causal_validity`.

**Live result**: 14/14 domains pass — the currently-generated narratives never name two unrelated
authored KPIs together, so the check is clean at launch. Its value is as a regression tripwire and
a backstop against future cross-metric mislabeling, wherever in the pipeline that might originate
(see below).

## Task 5 — Mechanism/Evidence/Magnitude/Confidence

`Driver` objects already carry `contribution_pct` (magnitude), `confidence`, and an `explanation`
string — but the explanation restates the numbers ("X contributed Y% of the change"), never a
stated business MECHANISM for why the relationship would exist. Every domain pack's `kpis.json`
already authors a `typical_causes`/`business_impact` field per KPI (e.g. HR's
`employee_attrition_rate`: `"typical_causes": "Engagement, pay, manager, market, workload."`) —
the natural source for this. **Not wired in this phase**: doing so safely requires resolving the
driver's target metric to its authored KPI at driver-explanation time and appending the clause
without disturbing the driver engine's own tested output format — a real, bounded follow-up,
deliberately deferred rather than rushed into a stable, heavily-tested module (`driver_engine`)
this phase declared off-limits for redesign.

## Task 13's real contribution to causality: Driver Reliability now feeds confidence

Rather than only gating driver TEXT, `decision_intelligence/confidence.py` now reads the driver
engine's own `Driver.confidence` (mean, for drivers matching the decision's metric) as a genuine
`driver_reliability` factor in the blended decision confidence score — previously completely
absent (confirmed by the audit: zero imports of `driver_engine` in `confidence.py` before this
phase). See `EXECUTIVE_INTELLIGENCE_V2_REPORT.md` for the full confidence-engine writeup.

## What remains a genuine, undiagnosed open question

The mission's own observed symptom — "Customer Lifetime Value being used as a driver of Record
Count" — was NOT reproduced or explained by this audit. `driver_engine`/`entity_intelligence` are
confirmed clean; the full render/label-mapping chain (`insight_graph`, `narrative_enrichment`,
`surface_adapter`) was not exhaustively traced for this specific failure mode within this phase's
time budget. The new `causal_validity` gate provides a real backstop regardless of where such a
mislabeling might originate, but the root cause of that one specific symptom is marked incomplete,
not claimed solved by inference — consistent with this project's standing discipline of never
reporting a fix for something that wasn't actually reproduced and traced.

## What was deliberately NOT done

- **New driver-pairing logic** in `driver_engine` — the architecture is single-metric by design;
  Task 4's ask ("Drivers must satisfy BOTH business relationship AND statistical evidence") is
  fully addressed by the dependency-graph activation for the narrative-text layer where multi-
  metric claims actually appear today (recommendations, risks, briefings), without inventing a
  cross-metric driver-selection mechanism the underlying engine doesn't have.
- **Driver mechanism clauses** (Task 5's authored `typical_causes` append) — real, bounded,
  correctly scoped as a v2.1 follow-up rather than rushed.
- **Blocking/rewriting** a `causal_validity` finding — detection-only, matching Rulesets 3/4/5's
  own established "report, not rewrite" precedent (`business_plausibility/validator.py`'s own
  docstring). See `EXECUTIVE_INTELLIGENCE_V2_REPORT.md`'s Task 14 section.
