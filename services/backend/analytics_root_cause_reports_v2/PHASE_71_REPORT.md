# Phase 71 — Failure Attribution & Root Cause Analysis Engine: master report

## What was built

``analytics_root_cause/`` (11 modules) — a deterministic attribution layer over Phase 70's own
findings. For every one of the 425 findings Phase 70 detected across 81
dashboards, this phase answers: which module produced it, which deterministic rule inside that
module, and what repair would fix it — using architectural facts this session already built,
audited, or fixed (v2.0's KPI-ranking root cause, Phase 69's causal graph/objective engine, Phase
70's own evaluators), not a guess and not an LLM.

## Biggest root causes (by dashboards affected)

- narrative_planner.select_archetype / executive_narrator: 57 dashboards (70%)
- recommendation_engine.build_recommendations: 47 dashboards (58%)
- narrative_planner / executive_narrative / narrative_graph.render_dashboard: 33 dashboards (41%)
- query_dashboard.builder._lead_with / dashboard_intelligence.widget_planner: 29 dashboards (36%)
- connector_forecasting.engine / dashboard_intelligence.forecast_confidence: 24 dashboards (30%)
- executive_metric_intelligence.headline / metric_intelligence.build_metric_ranking: 23 dashboards (28%)

## Top priority fixes (Step 12 — fix the SYSTEM, not one dashboard)

1. Require the archetype template to interpolate the actual headline KPI's business concept name, not just a generic trend word. — fixes 57 dashboards
2. Add a token-similarity dedup pass across rendered narrative blocks, matching executive_business_reasoning.insight_quality's novelty check. — fixes 33 dashboards
3. Require a non-empty, imperative action clause before a recommendation is emitted. — fixes 30 dashboards
4. Diversify section-level metric selection instead of reusing the lead metric in every section. — fixes 29 dashboards
5. Wire forecast_why() to bundle.drivers so the forecast explanation names an actual resolved business driver, not just a statistical proxy. — fixes 24 dashboards

## Failure cascades

59 of 81 dashboards show a failure propagating across more than one build stage —
see `FAILURE_CASCADE_REPORT.md` for the full list and average depth.

## Deliverables

`FAILURE_ROOT_CAUSE_REPORT.md`, `MODULE_IMPACT_REPORT.md`, `RULE_IMPACT_REPORT.md`,
`FAILURE_CASCADE_REPORT.md`, `HEADLINE_TRACE_REPORT.md`, `RECOMMENDATION_TRACE_REPORT.md`,
`ROOT_CAUSE_MATRIX.md`, `PRIORITY_FIX_MATRIX.md`, this file.

## Scope discipline

No UI changes, no LLM, no new reasoning, no new dashboard components — every attribution is a
static architectural fact or arithmetic over Phase 70's own already-computed numbers. This phase
diagnoses; it does not remediate.
