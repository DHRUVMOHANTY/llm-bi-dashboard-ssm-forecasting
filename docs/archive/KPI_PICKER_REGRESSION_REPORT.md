# Regression Report

Mission: KPI Picker Integration Fix, Step 9 — domain validation, plus the general regression
check this project always runs before calling a backend change safe.

(Named `KPI_PICKER_REGRESSION_REPORT.md` rather than `REGRESSION_REPORT.md` to avoid colliding
with an existing file at repo root from an earlier mission — same collision-avoidance convention
used throughout this session.)

## Step 9 — Dashboard KPIs vs Picker KPIs, across domains

Tested against real, persisted, semantic dashboards **without regenerating them** — i.e. the
exact failure mode this fix targets (a dashboard the currently-running backend process has never
built, loaded purely from `_REGISTRY`'s on-disk cache).

| Domain | Dashboard id | Rendered KPI **widgets** | Distinct **metrics** on those widgets | Picker `kpiCount` | Match? |
|---|---|---|---|---|---|
| HR | sem-hr-data-423465-medium | 2 | 1 (both widgets are "Payroll Cost") | 1 | ✓ |
| Finance | sem-hpcl-finance-dat-719890-medium | 5 | 4 | 4 | ✓ |
| Retail | sem-hpcl-retail-data-700526-medium | 4 | 3 | 3 | ✓ |
| Marketing | sem-marketing-data-5a3d4e-medium | 5 | 4 | 4 | ✓ |
| Manufacturing | sem-manufacturing-da-25852d-medium | 4 | 4 | 4 | ✓ |
| CRM | sem-crm-data-b9de55-medium | 4 | 4 | 4 | ✓ |
| Logistics | sem-logistics-data-47dd0e-medium | 6 | 5 | 5 | ✓ |
| Sales | *(not found as a distinct persisted domain in this environment's dataset library)* | — | — | — | not tested |

**Every domain tested shows the picker's `kpiCount` equal to the number of DISTINCT metrics the
dashboard renders** — confirmed by manually inspecting the raw widget JSON for the one case where
widget-count and metric-count differ (HR: 2 widgets, "Payroll Cost" value card +
"Projected Payroll Cost" forecast-outlook card, same `metric` field — see
[CANONICAL_KPI_REGISTRY.md](CANONICAL_KPI_REGISTRY.md) for why de-duplicating by metric is
correct, not a bug). **Sales** was not independently validated — this environment's dataset
library did not surface a distinct "sales" domain separate from the others tested; flagged
honestly rather than assumed.

The original reported failure (CRM, `sem-crm-2a13d0-medium`, a stale test artifact whose
`datasetId` doesn't resolve at all) now returns its correct, non-zero KPI list — see
[KPI_PICKER_TRACE.md](KPI_PICKER_TRACE.md) for that exact before/after.

## Widget insertion — see WIDGET_INSERTION_REPORT.md

11/11 tested-or-equivalent chart-catalog types produced a 200 + valid widget on a
semantic dashboard (previously 0/11 — every one 400'd). Full table there.

## Post-ship fix: a real dashboard the user was actually using still 400'd

Minutes after shipping, live usage against `sem-db2af21d-dea5-48-dbca16-medium` (an uploaded HR
CSV, `datasetId = "csv:/app/uploads/db2af21d-....csv"`) hit "Couldn't add that — try a different
pick." — confirmed in `docker logs` as `insert-kpi`/`insert-chart` both returning 400, while the
picker itself (GET) correctly returned all 12 KPIs. Root cause: this dashboard was never in
`_SEM_DASHBOARDS` (not regenerated in the current process) and its `datasetId` isn't a `Dataset`
DB-table UUID either — the exact "cold cache" gap flagged as a known limitation in the original
GO/NO-GO (#4), just hit sooner than expected.

**Fix**: `intelligence_layer.dataset_key(config)` stamps every semantic dashboard's `datasetId`
as `f"{config.kind.value}:{file_path|database|...}"` (a Phase 30.6 identity string) — reversible
for file-based kinds. Added `_config_from_dataset_id()` as a third resolution tier in
`_resolve_dashboard_source`: when neither `_SEM_DASHBOARDS` nor a `Dataset`-table UUID resolves,
parse the `datasetId` string directly, verify the file/db still exists on disk, and rebuild a
live `ConnectionConfig` from it — for `csv`/`excel`/`sqlite` only (DSN-based kinds like
postgres/mysql/snowflake/bigquery/redshift are not attempted, since a bare database name alone
isn't enough to safely reconnect without host/port/credentials; those still 400 honestly, same
as before). Live-verified immediately after: both `insert-kpi` and `insert-chart` now return 200
on this exact dashboard.

## General regression check

- `python -m pytest tests/ -k "dashboard or insert or picker" -q` → **all passing**, no failures
  (re-run after the dataset-id fallback fix too).
- Full `python -m pytest tests/ -q` → **completed, same 4 pre-existing Northwind/asyncio-event-loop
  failures this project's every prior mission has reported, 0 new.**
- `npx tsc --noEmit` — identical error count (17) before and after this mission's frontend edits;
  none of the 17 attributable to any file this mission touched.
- No file under `metric_intelligence/`, `analysis_planner/`, `decision_intelligence/`,
  `business_plausibility/`, `qa_engine/`, `analytics_evaluation/`, `executive_narrative/`,
  `forecasting/`, `schema_assembler/presentation_builder.py`, `schema_assembler/memo_builder.py`,
  or `query_dashboard/builder.py`'s own `build_query_dashboard` entry point was modified.
