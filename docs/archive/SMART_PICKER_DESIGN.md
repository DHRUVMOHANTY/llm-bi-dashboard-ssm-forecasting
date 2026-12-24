# Smart KPI & Chart Picker — Design

UX-only sprint. **No analytics, forecasting, ranking, or business reasoning was changed** — see
[GO/NO-GO](SMART_PICKER_GO_NO_GO.md) for the explicit boundary check. Companion reports:
[KPI_DISCOVERY.md](KPI_DISCOVERY.md), [CHART_DISCOVERY.md](CHART_DISCOVERY.md),
[UX_VALIDATION.md](UX_VALIDATION.md), [SPRINT_REPORT.md](SPRINT_REPORT.md).

## Where this lives

The target of this sprint is `services/frontend/dashboard_v2/surface_editor/AddWidgetControl.tsx`
— the Dashboard Editor's "Add widget" toolbar, mounted in `app/dashboard/[id]/page.tsx` only while
Edit mode is on. Before this sprint it was a bare `[KPI]/[Chart] tab · free-text box · Add]` row
with **zero autocomplete** — the user had to already know a dataset's exact measure names and had
no way to see, search, or pick from the platform's actual supported chart shapes.

## What was built

1. **A new, read-only backend endpoint**: `GET /api/dashboard/{dashboard_id}/picker`
   (`services/backend/api/dashboard.py`). Given a dashboard id, it resolves the same source the
   dashboard was built from (semantic/connector-backed via `_SEM_DASHBOARDS`, or CSV via the
   `Dataset` table — the exact dual-path pattern `insert-kpi`/`insert-chart`/`/query` already use)
   and returns every discoverable measure, semantically classified via the **existing** Semantic
   Registry (Analytics Quality Sprint 1's `semantic_registry.build_semantic_registry`/
   `classify_semantic_type` — reused read-only, not re-implemented) plus any EKL-authored aliases
   (`business_plausibility.constraints.find_authored_kpi` / `_concept_aliases`, also reused
   read-only). See [KPI_DISCOVERY.md](KPI_DISCOVERY.md) for the exact response shape and how each
   field is sourced.
2. **A fixed, dataset-independent 14-entry chart catalog** (`chartCatalog.ts`, pure frontend data —
   no backend call needed, since the supported chart *shapes* don't vary by dataset): KPI Card,
   Line, Area, Bar, Stacked Bar, Pie, Donut, Scatter, Heatmap, Treemap, Radar, Funnel, Forecast,
   Table — matching the mission brief's own example list and its "14 Chart Types" count exactly.
   See [CHART_DISCOVERY.md](CHART_DISCOVERY.md).
3. **A reusable `SearchableMultiSelect` combobox** (`SearchableMultiSelect.tsx`) — one component
   powers both the KPI dropdown and the Chart-type dropdown: instant substring search over name +
   sublabel + alias text, semantic/icon badges, an optional advisory "Suggested" group, multi-select
   with per-item removal and "Clear all", empty-state text, and full keyboard support (↑/↓ to move,
   Enter to toggle, Esc to close, Tab to move on, type-to-search is just typing into the input).
4. **`AddWidgetControl.tsx` rewritten** to use the above: fetches picker options once per open,
   shows "Available — N KPIs · 14 Chart Types", lets the user multi-select KPIs or chart types
   before pressing one Add, and reports how many were added.

## What was deliberately NOT changed

- `insert-kpi` / `insert-chart` (`api/dashboard.py`) — the endpoints that actually compute and
  insert a widget — are **byte-for-byte unmodified**. The picker only makes their existing
  free-text `query` parameter easier to fill in correctly; it does not touch how a widget's data
  is computed, matched, or ranked.
- `_plan_chart`, `_match_measure`, `_match_dimension` — the existing chart-type/measure-matching
  heuristics — untouched. See [CHART_DISCOVERY.md](CHART_DISCOVERY.md) for the resulting, explicit
  boundary: picking an exact chart type in the new UI *biases* the query text sent to the existing
  endpoint; it does not force that exact shape, because the endpoint itself was never built to
  accept an explicit chart-type parameter and this sprint does not add one.
- Dashboard generation (`query_dashboard`, `studio_session`), ranking (`metric_intelligence`),
  forecasting, decision layer, evidence coverage, business plausibility, executive QA, analytics
  evaluation, narrative — none of these were opened for editing at all this sprint.

## Component map

```
AddWidgetControl.tsx
 ├─ fetches: dashboardApi.pickerOptions(dashId)   [NEW]
 ├─ KPI tab  → SearchableMultiSelect(items = picker KPIs, badges = semantic type)
 ├─ Chart tab → SearchableMultiSelect(items = CHART_CATALOG, suggested = f(selected KPI))
 └─ Add → existing dashboardApi.insertKpi / insertChart, once per selected item [UNCHANGED CALLS]

chartCatalog.ts       — static 14-entry catalog + badge/suggestion helpers  [NEW]
SearchableMultiSelect.tsx — generic combobox, used by both tabs             [NEW]
api.ts                — + PickerOptions/PickerKpi types + pickerOptions()  [ADDITIVE]
api/dashboard.py       — + GET /dashboard/{id}/picker (read-only)          [ADDITIVE]
```
