# Priority Fix Matrix — Phase 71, Step 11/12

Repairs ranked by how many DISTINCT dashboards each would improve if applied — never a
single-dashboard fix. Fixing rank #1 alone improves every dashboard listed in its own count,
simultaneously.

| Rank | Repair | Module | Fixes Codes | Dashboards Fixed |
|---|---|---|---|---|
| 1 | Require the archetype template to interpolate the actual headline KPI's business concept name, not just a generic trend word. | narrative_planner.select_archetype / executive_narrator | F020 | 57 (70%) |
| 2 | Add a token-similarity dedup pass across rendered narrative blocks, matching executive_business_reasoning.insight_quality's novelty check. | narrative_planner / executive_narrative / narrative_graph.render_dashboard | F004 | 33 (41%) |
| 3 | Require a non-empty, imperative action clause before a recommendation is emitted. | recommendation_engine.build_recommendations | F011 | 30 (37%) |
| 4 | Diversify section-level metric selection instead of reusing the lead metric in every section. | query_dashboard.builder._lead_with / dashboard_intelligence.widget_planner | F012 | 29 (36%) |
| 5 | Wire forecast_why() to bundle.drivers so the forecast explanation names an actual resolved business driver, not just a statistical proxy. | connector_forecasting.engine / dashboard_intelligence.forecast_confidence | F005 | 24 (30%) |
| 6 | Increase Executive Objective weight relative to the raw magnitude/tier score in the headline gate; author the metric as a KPI in the resolved Knowledge Pack. | executive_metric_intelligence.headline / metric_intelligence.build_metric_ranking | F001 | 23 (28%) |
| 7 | This is the SAME root cause as F001 — the systemic one. See EXECUTIVE_KPI_SELECTION_AUDIT.md (v2.0) for the full fix already applied to the live reasoning path; this failure persists in dashboards generated/rendered before that fix or via a render path the fix doesn't cover. | metric_intelligence.build_metric_ranking | F018 | 19 (23%) |
| 8 | Raise the minimum supporting-evidence count required before a recommendation is emitted. | recommendation_engine.build_recommendations | F003 | 17 (21%) |
| 9 | Derive the confidence label directly from the weighted score band, never independently. | decision_intelligence.confidence | F008 | 16 (20%) |
| 10 | Author the metric as a KPI in the resolved Knowledge Pack so classify_metric resolves it via the authored branch, not the tier-based fallback. | executive_metric_intelligence.classifier / dashboard_intelligence.widget_planner | F002 | 16 (20%) |
| 11 | Wire executive_business_reasoning.objective_engine's objective match into the narrative and executive-summary builders. | enterprise_knowledge / executive_business_reasoning.objective_engine | F006 | 13 (16%) |
| 12 | Validate and clamp contribution_pct at Driver-construction time. | driver_engine.engine | F014 | 13 (16%) |
| 13 | Add an exact-text dedup pass across every rendered narrative block. | narrative_graph.render_dashboard / render_memo | F019 | 7 (9%) |
| 14 | Suppress or downweight drivers below a minimum confidence/evidence threshold before rendering. | driver_engine.engine | F007 | 7 (9%) |
