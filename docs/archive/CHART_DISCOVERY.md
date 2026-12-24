# Chart Discovery

Companion to [SMART_PICKER_DESIGN.md](SMART_PICKER_DESIGN.md). Covers mission Steps 4–6, and is
explicit about a real backend limitation this sprint intentionally did not fix.

## Step 4/5 — the catalog

`services/frontend/dashboard_v2/surface_editor/chartCatalog.ts` — a fixed, dataset-independent
list of 14 entries, matching the mission brief's own example set and count:

| Type | Label | Icon |
|---|---|---|
| kpi_card | KPI Card | ▦ |
| line | Line Chart | 📈 |
| area | Area Chart | 📉 |
| bar | Bar Chart | 📊 |
| stacked_bar | Stacked Bar | 📊 |
| pie | Pie Chart | 🥧 |
| donut | Donut Chart | 🍩 |
| scatter | Scatter | ⚬ |
| heatmap | Heatmap | 🔥 |
| treemap | Treemap | 🌳 |
| radar | Radar | 🕸️ |
| funnel | Funnel | ⏳ |
| forecast | Forecast | 📉 |
| table | Table | 📋 |

No backend call is needed to list these — chart *shapes* don't vary per dataset, only which ones
make sense for a given KPI does (Step 6), which is computed client-side from two dataset-level
flags the picker endpoint already returns (`hasTimeDimension`, `hasCategoricalDimension`) plus the
selected KPI's semantic type.

## Step 6 — suggestions are advisory, per the mission's own words

`chartCatalog.ts::suggestedCharts(kpi, hasTimeDimension, hasCategoricalDimension)`:
- Time-series-capable KPI (or a dataset with a time dimension) → suggests `forecast`, `line`, `area`.
- Always → suggests `kpi_card`.
- A categorical dimension exists → suggests `bar`, `donut`, `treemap`.

This is a simple, transparent, advisory heuristic — not a ranking, not a business-reasoning
engine, and every other chart type remains fully selectable regardless (mission: "Suggestions are
advisory only. Users may still select any chart.").

## The honest limitation: chart TYPE selection does not force an exact shape today

The mission's strict rules forbid changing Dashboard Generation, so this sprint did **not** touch
`api/dashboard.py::insert_chart` / `_plan_chart`. Reading that endpoint (unedited by this sprint)
shows it was never built to accept an explicit chart-type parameter at all — it only accepts a
free-text `query` string and decides the shape itself via keyword heuristics:

- `"trend"`/similar words + a time dimension → **line**
- `"share"`/similar words + a low-cardinality dimension (≤12) → **donut**
- otherwise → **bar**

That is the *entire* set of shapes `insert-chart` can currently produce — pie/scatter/heatmap/
treemap/radar/funnel/stacked_bar/area/table are not producible by this endpoint today, regardless
of anything the new picker does. So: when a user selects, say, "Treemap" in the new picker and
presses Add, `AddWidgetControl` sends the existing endpoint a query built from the selected KPI's
name plus that entry's `queryHint` (e.g. `"Payroll Cost breakdown by"`) — the closest achievable
nudge toward that shape — but the endpoint may still return a bar chart if no dimension/keyword
match steers it otherwise. This is disclosed here explicitly rather than silently overselling what
the picker guarantees; fixing `insert-chart` to accept an explicit chart-type parameter would be a
reasonable, small follow-up, but it touches dashboard-generation-adjacent code this mission's
strict rules put out of bounds, so it was not attempted.

## Also disclosed: `insert-kpi`/`insert-chart` do not support semantic (studio-session) dashboards at all today

Independent of this sprint: `insert_kpi`/`insert_chart` resolve `dataset_id` via
`uuid.UUID(str(schema.get("datasetId")))`, which only succeeds for CSV-uploaded datasets tracked
in the `Dataset` DB table. Every studio-session/semantic dashboard (HR, Finance, Marketing,
Retail, Manufacturing, CRM, Sales, Logistics — the exact validation domains this mission lists)
stamps a non-UUID `datasetId` (e.g. `"csv:/app/data/hr_data.csv"`), so both endpoints already
returned `400 "Dashboard has an invalid datasetId."` for these dashboards **before this sprint's
changes**, unrelated to anything built here (confirmed by direct code reading — this sprint added
no lines to either function's body, only new functions after them). The new `GET .../picker`
endpoint deliberately supports BOTH dashboard types (it mirrors the SAME dual-path pattern
`/query` already uses for reading, rather than the narrower one-path pattern `insert-kpi`/
`insert-chart` use for writing) so the picker itself works everywhere — but pressing "Add" on a
semantic dashboard will still hit this pre-existing 400. This is a real, pre-existing usability
gap this sprint did not introduce and, per the "no dashboard generation changes" rule, did not fix.
