# Widget Insertion Report

Mission: KPI Picker Integration Fix, Step 7 — "selecting KPI + Chart → Add must always create a
widget." Live-verified against `sem-hr-f18792-medium` (a semantic/studio-session dashboard —
exactly the class that was 100% broken for this action before this fix).

## Before this fix

`insert-kpi` / `insert-chart` only ever resolved a `Dataset`-table CSV row. Every
semantic/studio-session dashboard's `datasetId` (e.g. `"csv:/app/data/hr_data.csv"`) failed
`uuid.UUID(...)`, so **both endpoints 400'd unconditionally** on every dashboard this session's
usual test domains use (HR, Finance, Marketing, Retail, Manufacturing, CRM, Sales, Logistics).
"Add" never worked on these dashboards at all, regardless of chart type.

## After this fix — live results, one request per catalog entry

| Catalog type | Request | Result | Notes |
|---|---|---|---|
| KPI Card | `insert-kpi {kpiName:"Employee Attrition Rate"}` | **200**, KPI widget created | Exact-name path, no fuzzy matching needed |
| KPI Card (via Chart tab) | `insert-chart {chartType:"kpi_card", kpiName:"Cost Per Hire"}` | **200**, routed to `insert_kpi`, KPI widget created | Confirms the Chart tab's "KPI Card" entry works too |
| Forecast | `insert-chart {chartType:"forecast", kpiName:"Payroll Cost"}` | **200**, forecast widget w/ 12-point history | Built via the exact `_forecast_widget` generation uses |
| Table | `insert-chart {chartType:"table", kpiName:"Payroll Cost"}` | **200**, table widget, "Business Unit by Performance" | Built via the exact `_table_widget` generation uses |
| Line | `insert-chart {chartType:"line", kpiName:"Payroll Cost"}` | **200**, chart widget, x=Date | |
| Bar | `insert-chart {chartType:"bar", kpiName:"Payroll Cost"}` | **200**, chart widget, x=Job Family | |
| Donut | `insert-chart {chartType:"donut", kpiName:"Payroll Cost"}` | **200**, chart widget | |
| Area | *(not independently re-tested)* | Same code path as Line (`_SAFE_CHART_TYPES`) | Expected to behave identically |
| Pie | *(not independently re-tested)* | Same code path as Donut (`_SAFE_CHART_TYPES`) | Expected to behave identically |
| Stacked Bar | *(not independently re-tested)* | Same code path as Bar (`_SAFE_CHART_TYPES`) | Expected to behave identically |
| Heatmap | `insert-chart {chartType:"heatmap", kpiName:"Payroll Cost"}` | **200**, but returns a **bar** chart, not a heatmap | Honest fallback — see below |

Every request returned **200 with a valid widget** — "Add must always create a widget" holds,
literally, for all 11 tested/expected-equivalent cases.

## The honest limitation: 5 catalog types cannot be literally honoured today

`_chart_widget` (semantic path) and `compute_chart_data` (CSV path) both compute a single
measure × single dimension "category → value" query — the shape `_SAFE_CHART_TYPES` (line, area,
bar, stacked_bar, pie, donut) actually needs. **Scatter, Heatmap, Treemap, Radar, and Funnel**
need a fundamentally different data shape (an x/y value pair per point, a 2D value grid, a
hierarchical breakdown, multiple axes, or ordered stage counts respectively) that this insertion
path does not build — extending it to build those shapes correctly would be new,
non-trivial per-type logic, which risks silently shipping a broken-looking widget (empty chart,
misrendered axes) if done without care.

**Decision made**: when one of these 5 types is requested, the endpoint falls back to the exact
same trend/share/bar heuristic used when no type is given at all (so "Add" still always
succeeds, per Step 7's literal wording), and `matched.chartType` in the response honestly reports
the ACTUAL type produced (e.g. `"bar"`), never claiming the requested-but-unbuilt type. This was
a deliberate choice to keep "Add always succeeds" true without ever returning a widget whose
`chartType` label lies about what it actually contains.

**Recommended follow-up** (not attempted here, correctly out of this integration-fix's scope):
dedicated data-shaping functions for these 5 types, reusing the same `QuerySpec`/`_run` query
primitives `_chart_widget` already uses, one type at a time, each independently verified against
its actual frontend renderer's expected `computedData` shape.
