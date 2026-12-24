# Integration Report

Mission: KPI Picker Integration Fix. What changed, file by file, and why each change is an
integration fix rather than an analytics change.

## Root cause (see [KPI_PICKER_TRACE.md](KPI_PICKER_TRACE.md) for the full trace)

The Picker and the Dashboard used two independent KPI-discovery paths. The Dashboard's path
(read a persisted, disk-backed schema) is robust. The Picker's path (`_SEM_DASHBOARDS`, an
in-memory-only, per-process cache; or a CSV `Dataset`-table UUID lookup that never matches a
semantic dashboard's non-UUID `datasetId`) is fragile and silently empty in exactly the
situations real usage hits most often: after a backend restart, or for any dashboard opened
without regenerating it in the current process. The frontend's error handling then converts
ANY picker failure into a bare "0 KPIs Available."

## Backend changes — `services/backend/api/dashboard.py`

0. **Third resolution tier, added post-ship after a live failure**: `_config_from_dataset_id`
   parses a `datasetId` string of the `f"{kind}:{path}"` shape (`intelligence_layer.dataset_key`'s
   own stamping convention) and rebuilds a live `ConnectionConfig` directly from it — for
   `csv`/`excel`/`sqlite` only — when neither `_SEM_DASHBOARDS` nor a `Dataset`-table UUID
   resolves. This is what makes `insert-kpi`/`insert-chart` work on a dashboard that was never
   regenerated in the current process (the same "cold cache" class of dashboard the picker's
   Step-1 fix already handles for *reading*, now also handled for *writing*). See
   KPI_PICKER_REGRESSION_REPORT.md for the live before/after.
1. **New shared resolver** `_resolve_dashboard_source(dashboard_id, schema, db)` — the ONE place
   that decides whether a dashboard's source is semantic (`_SEM_DASHBOARDS`) or CSV (`Dataset`
   table), returning a small `_SemanticSource`/`_CSVSource` wrapper or `None`. Replaces three
   separately-written, independently-drifting resolution blocks (one each in the old
   `insert_kpi`, `insert_chart`, and the picker endpoint) with one. This directly satisfies Step
   3/10 — "remove duplicate discovery logic."
2. **Picker rewritten to be schema-first**: `_picker_baseline_from_schema` (canonical, always
   correct) + `_picker_enrichment` (best-effort, via the shared resolver) — see
   [CANONICAL_KPI_REGISTRY.md](CANONICAL_KPI_REGISTRY.md) for the full design. The picker can no
   longer report zero KPIs while the dashboard itself has KPI widgets.
3. **`insert_kpi` / `insert_chart` extended to resolve semantic sources too** (Step 7) — both
   previously ONLY worked for CSV `Dataset`-table dashboards; every semantic/studio-session
   dashboard 400'd unconditionally. Now both branch on `_resolve_dashboard_source`'s result and,
   for the semantic branch, build the widget via the EXACT SAME constructor functions dashboard
   generation itself uses (`query_dashboard.builder._kpi_widget` / `_chart_widget` /
   `_forecast_widget` / `_table_widget`) — zero new computation logic invented, 100% reuse.
4. **Request models extended, backward compatibly**: `InsertKpiRequest.kpiName`,
   `InsertChartRequest.kpiName` / `chartType` / `dimensionName` — all optional, all additive.
   Old callers sending only `query` behave exactly as before (fuzzy free-text matching, CSV path
   unchanged). New callers (the picker) send an exact name and type, skipping fuzzy matching
   entirely — this is what makes Step 7 "Add must always create a widget" achievable: an exact
   name/type can't be "not matched."
5. **Diagnostics** (Step 8) — `logger.info`/`logger.warning` lines at every stage: rendered KPI
   widget count, enrichment registry count, final picker count, a widget-factory-input log line
   in both `insert_kpi` and `insert_chart`. See [KPI_PICKER_REGRESSION_REPORT.md](KPI_PICKER_REGRESSION_REPORT.md)
   for the one caveat: this environment's root logger is at `WARNING`, so the `INFO` lines don't
   currently surface in `docker logs` (an existing, unrelated deployment setting, not a defect in
   this fix — the `WARNING`-level mismatch alert was confirmed to fire correctly when tested).

## Frontend changes

- `shared/utilities/api.ts` — `insertKpi`/`insertChart` gained optional `kpiName`/`chartType`/
  `dimensionName` parameters, all additive (existing call shape still compiles and works).
- `dashboard_v2/surface_editor/AddWidgetControl.tsx` — now passes the Picker's exact selected KPI
  name and exact chart-catalog type through to the backend, instead of relying purely on free-text
  matching. Two lines changed (`run()`'s `insertKpi`/`insertChart` calls); nothing else in the
  component was touched.

## Why this is integration, not analytics

Every new code path calls an EXISTING, unmodified function to do the actual computation
(`_kpi_widget`, `_chart_widget`, `_forecast_widget`, `_table_widget`, `classify_semantic_type`,
`build_semantic_registry`). Nothing in `metric_intelligence`, `analysis_planner`,
`decision_intelligence`, `business_plausibility`, `qa_engine`, `analytics_evaluation`,
`executive_narrative`, `schema_assembler/presentation_builder.py`, `schema_assembler/
memo_builder.py`, or `query_dashboard/builder.py`'s own generation entry point
(`build_query_dashboard`) was opened for editing. The fix is entirely about **which existing
function gets called, and from which already-computed data**, never about changing what any of
them compute.
