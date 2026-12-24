# Rule Impact Report — Phase 71, Step 6

Deterministic rules ranked by how many dashboards they caused a failure in.

| Rule | Module | Dashboards Affected |
|---|---|---|
| The archetype template names a generic trend word, never the actual headline KPI's business concept. | narrative_planner.select_archetype / executive_narrator | 57 |
| No cross-surface semantic-deduplication pass runs between drivers/risks/recommendations before rendering. | narrative_planner / executive_narrative / narrative_graph.render_dashboard | 33 |
| The action field is not required to be non-empty before a Recommendation is emitted. | recommendation_engine.build_recommendations | 30 |
| Section-level metric selection reuses the lead/focus metric everywhere instead of diversifying by section intent. | query_dashboard.builder._lead_with / dashboard_intelligence.widget_planner | 29 |
| forecast_why() computes explanation from statistical signals only (history length, quality label, growth %) — never a named business driver. | connector_forecasting.engine / dashboard_intelligence.forecast_confidence | 24 |
| ROLE_TIER_SCORE (currency-additive tier-1) outranks a ratio/rate tier-2 KPI when the metric is unauthored in the resolved Knowledge Pack. | executive_metric_intelligence.headline / metric_intelligence.build_metric_ranking | 23 |
| ROLE_TIER_SCORE privileges CURRENCY_ADDITIVE (tier-1) over RATIO (tier-2) by construction — additivity metadata, not business signal (v2.0's own root-cause finding). | metric_intelligence.build_metric_ranking | 19 |
| Minimum supporting-evidence count is ~1 signal, not the mission's own '>=3 independent signals' bar. | recommendation_engine.build_recommendations | 17 |
| The confidence LABEL (Low/Good/High) is derived independently of the weighted score, so the two can drift apart. | decision_intelligence.confidence | 16 |
| classify_metric()'s unauthored-fallback branch promotes tier-1 currency metrics to EXECUTIVE by default. | executive_metric_intelligence.classifier / dashboard_intelligence.widget_planner | 16 |
| The narrative/summary builder does not consult authored or derived Executive Objectives when selecting what to discuss. | enterprise_knowledge / executive_business_reasoning.objective_engine | 13 |
| contribution_pct is not clamped or validated against a [-100, 100] bound at construction time. | driver_engine.engine | 13 |
| No exact-text dedup pass runs across rendered narrative blocks before display. | narrative_graph.render_dashboard / render_memo | 7 |
| No minimum confidence/evidence floor is enforced before a Driver is rendered. | driver_engine.engine | 7 |
