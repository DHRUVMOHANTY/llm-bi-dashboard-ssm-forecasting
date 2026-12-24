# Phase 71 — Failure Attribution & Root Cause Analysis Engine: master report

## What was built

``analytics_root_cause/`` (11 modules) — a deterministic attribution layer over Phase 70's own
findings. For every one of the 341 findings Phase 70 detected across 76
dashboards, this phase answers: which module produced it, which deterministic rule inside that
module, and what repair would fix it — using architectural facts this session already built,
audited, or fixed (v2.0's KPI-ranking root cause, Phase 69's causal graph/objective engine, Phase
70's own evaluators), not a guess and not an LLM.

## Biggest root causes (by dashboards affected)

- narrative_planner.select_archetype / executive_narrator: 51 dashboards (67%)
- recommendation_engine.build_recommendations: 43 dashboards (57%)
- narrative_planner / executive_narrative / narrative_graph.render_dashboard: 25 dashboards (33%)
- query_dashboard.builder._lead_with / dashboard_intelligence.widget_planner: 24 dashboards (32%)
- executive_metric_intelligence.headline / metric_intelligence.build_metric_ranking: 23 dashboards (30%)
- connector_forecasting.engine / dashboard_intelligence.forecast_confidence: 20 dashboards (26%)

## Top priority fixes (Step 12 — fix the SYSTEM, not one dashboard)

1. Require the archetype template to interpolate the actual headline KPI's business concept name, not just a generic trend word. — fixes 51 dashboards
2. Add a token-similarity dedup pass across rendered narrative blocks, matching executive_business_reasoning.insight_quality's novelty check. — fixes 25 dashboards
3. Diversify section-level metric selection instead of reusing the lead metric in every section. — fixes 24 dashboards
4. Increase Executive Objective weight relative to the raw magnitude/tier score in the headline gate; author the metric as a KPI in the resolved Knowledge Pack. — fixes 23 dashboards
5. Require a non-empty, imperative action clause before a recommendation is emitted. — fixes 23 dashboards

## Failure cascades

55 of 76 dashboards show a failure propagating across more than one build stage —
see `FAILURE_CASCADE_REPORT.md` for the full list and average depth.

## Deliverables

`FAILURE_ROOT_CAUSE_REPORT.md`, `MODULE_IMPACT_REPORT.md`, `RULE_IMPACT_REPORT.md`,
`FAILURE_CASCADE_REPORT.md`, `HEADLINE_TRACE_REPORT.md`, `RECOMMENDATION_TRACE_REPORT.md`,
`ROOT_CAUSE_MATRIX.md`, `PRIORITY_FIX_MATRIX.md`, this file.

## Scope discipline

No UI changes, no LLM, no new reasoning, no new dashboard components — every attribution is a
static architectural fact or arithmetic over Phase 70's own already-computed numbers. This phase
diagnoses; it does not remediate.
