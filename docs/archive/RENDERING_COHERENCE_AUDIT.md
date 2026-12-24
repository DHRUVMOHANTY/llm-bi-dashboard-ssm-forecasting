# Rendering Coherence Audit

Audit-only sprint, triggered by a finding from the Production Integration sprint
(`PRODUCTION_VS_SHADOW.md`: Manufacturing's headline text named a metric that was never one of its
rendered KPI tiles, before or after that sprint's changes). This sprint traces WHY, across the
whole pipeline, for all 14 canonical domains. **No ranking, evidence, QA, schema, presentation, or
evaluator code was modified.** Every finding below is either direct code reading or live,
real-pipeline generation — never simulated or assumed.

## The question this sprint had to answer

"Does every rendered artifact faithfully represent the executive headline chosen by production
ranking?"

**No — for 4 of 14 domains (28.6%), it does not. But the failure is narrow, precisely diagnosed, and
concentrated in exactly two structural causes, not fourteen unrelated bugs.**

## Headline-line summary

- **Headline TEXT is coherent 14/14 (100%)** — the one thing that works. Every dashboard, memo, and
  presentation shows the identical, `ca.metric`-anchored headline sentence (verified live: byte-
  identical across all three surfaces for a 2-domain full-package spot-check).
- **Overall coherence across the 4 substantive rendered surfaces (KPI tiles, primary chart,
  forecast section, decisionLayer): 83.0% (39/47 evaluable cells)** — see `COHERENCE_MATRIX.md`.
- **Root cause is not fragmented.** Every mismatch found traces to one of exactly two mechanisms:
  (1) `registry.lead_forecast_metric`, computed in Phase 28 before the canonical headline
  (`ca.metric`, Phase 59A) exists, feeding drivers/risks/recommendations/forecastOutlook
  IDENTICALLY across dashboard, memo, and presentation (verified live); (2) `dashboard_intelligence/
  section_planner.py::plan_kpis`, a Phase-22.5-era KPI-row selector that has never consulted the
  Executive Metric Hierarchy classifier at all. Full detail: `PIPELINE_TRACE.md`,
  `ROOT_CAUSE_ANALYSIS.md`, `MODULE_OWNERSHIP.md`.

## Issue classification (Step 6)

| Issue | Class | Why |
|---|---|---|
| `registry.lead_forecast_metric` never receives `evidence_coverage` (feeds decisionLayer × 3 surfaces + forecast slide) | **Architectural** | Ordering constraint — Phase 28 (where this is computed) runs before Phase 59A (where `ca.metric` is computed); the value structurally cannot know about a pick that doesn't exist yet |
| `select_forecast_measures`'s narrow, adapter-less forecast candidate pool (root cause of "Record Count" winning on LPG/CRM/Manufacturing) | **Architectural** + **Implementation** | The narrow pool construction is a design choice (Phase 29A.4-era); the missing adapter/bundle threading within that design is a straightforward implementation gap |
| `decision_layer_block` has no `metric` override parameter | **Implementation** | A single missing parameter, same pattern already used elsewhere (`driver_engine.build_drivers`'s `metric=`) — not a redesign |
| `dashboard_intelligence/widget_planner.build_context` called without `bundle`/`evidence_coverage` (charts) | **Implementation** | Same gate function, same signature already supports these arguments — a threading gap, not new code |
| `plan_kpis` never consults `classify_metric`/`hierarchy_preferred_headline` | **Legacy compatibility** | Predates Phase 67A (when the Executive Metric Hierarchy was introduced) entirely; never retrofitted |
| `presentation_builder._build_forecast_slide` direct `lead_forecast_metric` read | **Legacy compatibility** | Phase 29A.4's own stated design goal was cross-surface consistency (dashboard/memo/presentation agree) — achieved, just anchored to the pre-Phase-59A value |
| No chart/forecast widget rendered at all (LPG, CRM, Chinook, Manufacturing, Superstore; HR's empty decisionLayer) | **Renderer limitation** | Data/reachability-driven (no forecast-eligible measure, no chart dimension, no material driver/risk/rec) — unrelated to headline selection, not a coherence defect |

## What this audit found that the Production Integration sprint's own reports did not know

`PRODUCTION_VS_SHADOW.md` attributed Manufacturing's KPI-tile disconnect to `widget_planner.
build_context`. This audit found that's imprecise: the ACTUAL KPI row comes from `plan_kpis`
(`dashboard_intelligence/section_planner.py`), a structurally different and even older mechanism
that doesn't call `hierarchy_preferred_headline` at all — `widget_planner.build_context`'s
`ctx.headline` drives charts and forecast-candidate seeding, not the KPI row. Both are real,
independent gaps; they were previously conflated into one. This audit also found the disconnect is
substantially worse than "headline vs. tiles": Manufacturing's entire decisionLayer (all 4 driver
cards, the sole risk card, the forecastOutlook) is anchored to **"Record Count"** — a metric
Ruleset 1 (Phase 67A) explicitly says must never be presented as a business-relevant headline — not
to "Machine Availability" (the pre-Production-Integration pick) as the earlier reports assumed.
`Record Count`'s presence traces to `select_forecast_measures`'s forecast-candidate pool collapsing
to a single, non-business entry for this domain (verified live).

## Success criteria check

- No production behavior changed: confirmed — this sprint touched zero `.py` files under
  `services/backend` other than its own scratch capture scripts (run from `/tmp` inside the
  container, never `/app`, and deleted after use).
- No benchmark changed: confirmed — no evaluator, no ranking, no evidence generation was invoked in
  a way that could alter a persisted score; the 14 dashboards regenerated for this audit are
  read-only observations of the SAME code the Production Integration sprint already shipped and
  benchmarked.
- Understanding improved: yes — a precise, module-level map of every place "the headline metric" is
  independently decided, why the 4 real divergences happen, and a scoped, risk-rated repair order
  (`REPAIR_PRIORITY.md`) for a future sprint to act on.

## Reports in this sprint

`PIPELINE_TRACE.md` (Step 1), `COHERENCE_MATRIX.md` (Step 2), `ROOT_CAUSE_ANALYSIS.md` (Step 3),
`MODULE_OWNERSHIP.md` (Step 4), this file (Steps 5-6), `REPAIR_PRIORITY.md` (Step 7).
