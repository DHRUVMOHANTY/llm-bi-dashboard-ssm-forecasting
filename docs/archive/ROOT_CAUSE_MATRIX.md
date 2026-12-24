# Root Cause Matrix — Phase 71, Step 3

Modules (rows) x failure codes (columns) — cell = instance count. Read a row to see everything one
module is responsible for; read a column to see every module that can produce a given failure code.

| Module | F001 | F002 | F003 | F004 | F005 | F006 | F007 | F008 | F011 | F012 | F014 | F018 | F019 | F020 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| recommendation_engine.build_recommendations |  |  | 34 |  |  |  |  |  | 34 |  |  |  |  |  |
| narrative_planner.select_archetype / executive_narrator |  |  |  |  |  |  |  |  |  |  |  |  |  | 52 |
| narrative_planner / executive_narrative / narrative_graph.render_dashboard |  |  |  | 48 |  |  |  |  |  |  |  |  |  |  |
| connector_forecasting.engine / dashboard_intelligence.forecast_confidence |  |  |  |  | 36 |  |  |  |  |  |  |  |  |  |
| enterprise_knowledge / executive_business_reasoning.objective_engine |  |  |  |  |  | 33 |  |  |  |  |  |  |  |  |
| query_dashboard.builder._lead_with / dashboard_intelligence.widget_planner |  |  |  |  |  |  |  |  |  | 24 |  |  |  |  |
| executive_metric_intelligence.headline / metric_intelligence.build_metric_ranking | 23 |  |  |  |  |  |  |  |  |  |  |  |  |  |
| driver_engine.engine |  |  |  |  |  |  | 7 |  |  |  | 13 |  |  |  |
| decision_intelligence.confidence |  |  |  |  |  |  |  | 16 |  |  |  |  |  |  |
| metric_intelligence.build_metric_ranking |  |  |  |  |  |  |  |  |  |  |  | 14 |  |  |
| narrative_graph.render_dashboard / render_memo |  |  |  |  |  |  |  |  |  |  |  |  | 5 |  |
| executive_metric_intelligence.classifier / dashboard_intelligence.widget_planner |  | 2 |  |  |  |  |  |  |  |  |  |  |  |  |
