# UX Validation

Companion to [SMART_PICKER_DESIGN.md](SMART_PICKER_DESIGN.md). Honest account of what was
verified, how, and what was not — per this project's own standard ("if you can't test the UI,
say so explicitly rather than claiming success").

## What was verified live

**Backend endpoint, over real HTTP, against the running `aibi_backend` container** (not just a
direct function call — the actual FastAPI route, after a container restart to load the new code):

```
POST /api/studio/session  {config: HR csv, message: "build a dashboard on payroll cost"}
  → artifact_id: sem-hr-f18792-medium
GET /api/dashboard/sem-hr-f18792-medium/picker
  → 12 KPIs, correctly semantically typed, hasTimeDimension=true, hasCategoricalDimension=true
```

Full response cross-checked in [KPI_DISCOVERY.md](KPI_DISCOVERY.md) — matches the mission's own
example KPI list almost verbatim, confirming both the discovery path and the Semantic Registry
classification are working correctly end-to-end on real data, not just in isolation.

**Existing endpoints confirmed unchanged**: `insert-kpi` was called against the same dashboard
post-change and produced the exact same `400 "Dashboard has an invalid datasetId."` that direct
code reading confirms is pre-existing (unedited) behavior — i.e. this sprint did not regress it,
and did not silently "fix" it either (see [CHART_DISCOVERY.md](CHART_DISCOVERY.md)).

**Page-level regression check**: `http://localhost:3000/dashboard/sem-hr-f18792-medium`
screenshotted via headless Edge after all frontend changes — the dashboard renders normally (KPI
cards, Leadership Decision block, executive insight banner all present, matching the exact same
dashboard verified in the Package Consistency Audit earlier this session). No error overlay, no
blank page, no console-visible crash in the frontend container logs. This confirms the new/edited
files (`AddWidgetControl.tsx`, `SearchableMultiSelect.tsx`, `chartCatalog.ts`, `api.ts`) compile
cleanly under Next.js's dev server and don't break the page that mounts them.

**Type checking**: `npx tsc --noEmit` run against the whole frontend after all edits. Zero errors
attributable to any of the 4 new/edited files. The errors that ARE present (`mocks/index.ts`,
`shared/theme_engine/registry.ts`, `shared/schema_types/index.ts`,
`presentation_engine_v2/export/onScreenCapture.ts`) are pre-existing and unrelated — confirmed by
filename, none touched this sprint.

## What was NOT independently verified — disclosed, not hidden

The `AddWidgetControl` toolbar only renders in the dashboard viewer's **Edit mode**, which is
local React (Zustand) state toggled by clicking an "Edit" button — there is no URL parameter to
enter Edit mode directly, and no browser-automation tool (Playwright/Selenium/CDP scripting) was
available in this environment to script a click-through. So the following were verified by
**careful code review**, not by driving a real browser:

- The KPI/Chart tab toggle, opening the combobox, and the multi-select toggle/removal/"Clear all"
  interactions.
- Keyboard navigation (↑/↓/Enter/Esc/Tab) inside `SearchableMultiSelect`.
- The "Suggested" section ordering and the "All" divider placement.
- The empty-state helper text ("Select one or more KPIs." / "Choose a visualization.").

**Recommendation**: before treating this as fully production-verified, do one manual click-through
per the golden path below — it should take under two minutes:
1. Open any dashboard → click **Edit** → click **Add widget**.
2. KPI tab: type "pay" → confirm it filters to Payroll Cost-like entries with a `₹` badge; select
   two KPIs → confirm both show as removable chips + "2 selected · Clear all"; press **Add** →
   confirm two KPI cards appear on the dashboard.
3. Chart tab: confirm a "Suggested" group appears above "All" for whichever KPI is selected;
   arrow-key down through the list, press Enter to select, Esc to close the dropdown without
   losing the selection; press **Add**.
4. Confirm `Escape`/click-outside closes the dropdown, and that re-opening after "done" refetches
   nothing stale (or at least doesn't error).

## Domain coverage of the live-verified path

Verified against **HR** only (identical dataset used throughout this session's other missions, so
its exact semantic types were already known and cross-checkable). The picker endpoint's logic is
dataset-agnostic (it reads `model.all_measures()`/`catalog` generically, the same way every other
consumer of the semantic layer does), so Finance/Marketing/Retail/Manufacturing/CRM/Sales/
Logistics are expected to behave identically by construction — this was not independently
re-verified against each of those seven domains live, given the time budget for a UX-only sprint;
flagged as a reasonable, low-risk extrapolation rather than a confirmed fact for all eight.

## No regression to existing analytics

- Not applicable to check via `ci/run_gates.py` — this sprint touched no analytics-producing code
  path (ranking, forecasting, driver/risk/recommendation, decision layer, business plausibility,
  QA, evaluation). The one new backend function (`_picker_options_semantic` /
  `_picker_options_from_metadata`) only *reads* `model.all_measures()`/`metadata.measures` and
  classifies them for display — it computes no figures, runs no query against the data, and is
  never called by any dashboard-generation code path.
- The Semantic Registry functions reused (`build_semantic_registry`, `classify_semantic_type`,
  `find_authored_kpi`, `_concept_aliases`) were called exactly as Sprint 1 already calls them
  elsewhere — same signatures, same non-fatal degrade-to-`unknown`/`[]` behavior on failure.
