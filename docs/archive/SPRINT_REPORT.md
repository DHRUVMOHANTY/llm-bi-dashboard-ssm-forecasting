# Sprint Report — Smart KPI & Chart Picker (UX Sprint)

Companion to [SMART_PICKER_DESIGN.md](SMART_PICKER_DESIGN.md),
[KPI_DISCOVERY.md](KPI_DISCOVERY.md), [CHART_DISCOVERY.md](CHART_DISCOVERY.md),
[UX_VALIDATION.md](UX_VALIDATION.md), [SMART_PICKER_GO_NO_GO.md](SMART_PICKER_GO_NO_GO.md).

## Objective recap

Replace the Dashboard Studio's blind `[KPI] [Chart] [Search] [Add]` free-text row with a
discoverable, searchable, badge-labelled, multi-select picker — UX only, no analytics change.

## Files touched

**Backend (additive only — no existing function body edited):**
- `services/backend/api/dashboard.py` — added `_picker_adapter`, `_kpi_aliases`,
  `_picker_options_semantic`, `_picker_options_from_metadata`, and
  `GET /dashboard/{dashboard_id}/picker`, appended after the existing `insert-chart` endpoint.
  Nothing above that point in the file was changed.
- `services/backend/ci/picker_smoke_test.py` (new, standalone, not wired into any production
  path) — used to verify the new function directly before the HTTP round-trip test.

**Frontend:**
- `services/frontend/dashboard_v2/surface_editor/AddWidgetControl.tsx` — rewritten (same file,
  same mount point, same collapsed "Add widget" trigger button preserved verbatim).
- `services/frontend/dashboard_v2/surface_editor/SearchableMultiSelect.tsx` (new) — generic
  combobox, reused for both tabs.
- `services/frontend/dashboard_v2/surface_editor/chartCatalog.ts` (new) — static 14-entry chart
  catalog + badge/suggestion helpers.
- `services/frontend/shared/utilities/api.ts` — added `PickerKpi`/`PickerOptions` types and
  `dashboardApi.pickerOptions`; every existing export in the file is untouched.

## Mission steps — status

| Step | Requirement | Status |
|---|---|---|
| 1 | Searchable KPI dropdown, every discovered KPI | Done — live-verified, 12/12 on HR |
| 2 | Semantic badges from the Semantic Registry | Done — reuses Sprint 1's classifier read-only |
| 3 | Instant filtering + EKL aliases | Done (filtering); aliases wired but empty in this environment's default config (adapter off) — disclosed in KPI_DISCOVERY.md |
| 4 | Searchable Chart dropdown, all supported types | Done — static 14-entry catalog |
| 5 | Icons | Done |
| 6 | "Suggested" section, advisory only | Done — simple, transparent heuristic, never blocks other picks |
| 7 | Availability display, click-to-open | Done — "Available — N KPIs · 14 Chart Types" shown inline; clicking a tab opens that picker |
| 8 | Multi-select KPIs + Charts before Add, Clear All, remove individual | Done |
| 9 | Empty states, never blank | Done — helper text shown when nothing selected |
| 10 | Keyboard: arrows/enter/esc/type-to-search/tab | Done — see UX_VALIDATION.md for what was code-reviewed vs browser-driven |

## What's honestly incomplete or out of scope (see companion reports for full detail)

- Chart-type selection is **advisory**, not a guaranteed literal shape — `insert-chart`'s own
  3-shape heuristic (line/donut/bar) was not modified, per the "no dashboard generation changes"
  rule. See CHART_DISCOVERY.md.
- `insert-kpi`/`insert-chart` already 400 on every semantic/studio-session dashboard (HR, Finance,
  etc.) — a **pre-existing** gap, confirmed via code reading to predate this sprint, deliberately
  not fixed here since it's dashboard-generation-adjacent. See CHART_DISCOVERY.md.
- Interactive keyboard/click flows were verified by code review, not by an automated browser
  click-through (no browser-automation tool was available in this environment) — see
  UX_VALIDATION.md for the exact 2-minute manual QA script recommended before shipping.
- Live HTTP verification was performed against HR only; the other 7 listed domains are expected
  (by construction, not independently re-tested) to behave the same way.

## Regression check

No analytics, ranking, forecasting, driver/risk/recommendation, decision layer, business
plausibility, QA, or evaluation code was opened for editing. The one new backend code path only
reads and classifies already-discovered measures for display. `ci/run_gates.py` was not re-run for
this sprint since nothing in its measured surface (dashboard/memo/presentation generation output)
was touched — confirmed by the fact that no generation-path file has a diff.
