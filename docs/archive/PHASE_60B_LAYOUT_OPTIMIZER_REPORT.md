# PHASE 60B — Dashboard Layout Optimizer Report

## Mission
Eliminate unnecessary whitespace in the dashboard grid, stop insight-card text from
clipping, and pack every section densely — verified against the live rendered frontend,
not just the JSON.

---

## Root Cause Analysis

The real defects were in the **frontend renderer**, not only the cached JSON. An early
JSON-only pass (changing `h` values and repacking `y`) did NOT fix the visible page,
because two renderer bugs re-introduced the whitespace at render time.

### 1. Orphan layout entries rendered as empty cells
42 of 63 dashboards contain layout slots for widgets that are **absent from
`schema.widgets`** — `exec_summary`, some `exec_insight_*`, `kpi_record_count`, etc.
These were removed from `widgets` upstream (dedup / vanity-count demotion) but their
layout slots were left behind. `DashboardRenderer` rendered each as an empty `<div>`,
producing invisible cells that still occupy grid rows.

### 2. `sortSectionLayout` dumped orphans into a phantom section
Because those orphan widgets have no entry in the widget→section map,
`getSectionId()` returned `'__unknown__'`. That bucket sorts as a "theme section"
(priority 10) and was **packed at the very bottom of the grid at inflated y-values**.
On `sem-biz-detailed` this pushed the grid height from 7 real rows to **15 rows** —
~1,500 px of empty white below the last visible card.

### 3. `sortSectionLayout` preserved internal gaps
It repacked sections with `y = nextY + (item.y − minY)`, preserving the original
offsets. When an orphan (e.g. the full-width `exec_summary` at rows 5–6) was removed,
its 2-row hole remained between the section header and the first card.

### 4. Insight cards clipped at h=2
`WidgetWrapper` has `overflow-hidden`, so any card whose content exceeds its fixed grid
height is cut off. At `h=2` (≈ 158 px) a 3-line insight at narrow (3-across / w=4) width
overflows and the last line is clipped. `h=4` (the pre-Phase-60B value, ≈ 362 px)
reserved dead space; `h=2` clipped. The content-aware height is **`h=3`** (≈ 244 px):
a title bar + severity badge + up to ~4 lines with no clip and no dead space.

---

## Changes Made

### Frontend renderer (fixes the live page for all dashboards, all ages)

**`dashboard_v2/renderer/DashboardRenderer.tsx`**
- Drop orphan layout entries: a non-divider slot whose `widgetId` is not in `widgetMap`
  is excluded from the grid entirely (no empty cell, no reserved height).
- Drop section dividers left with no body widget after orphan/KPI removal, so no lone
  header bars remain.

**`dashboard_v2/layouts/sortSectionLayout.ts`**
- Rewrote the packer to **compact rows within each section**: the header leads at the
  running `y`, then body items are bucketed into rows by their incoming `y` and stacked
  consecutively with zero internal gaps. Grid height now tracks content exactly, so no
  phantom whitespace is reserved below the last widget.

### Backend builders (new generations are compact by construction)

| File | Change |
|---|---|
| `schema_assembler/dashboard_builder.py` | `insights_row`: insight cards `h=3` (was `h=2`); `current_y += 3` |
| `narrative_graph/render_dashboard.py` | `_stack_layout`: insight/wide cards `h=3`, KPI cards `h=2` (KPIs are lifted to the top anchor, so their grid height is cosmetic) |

### 63 cached dashboard JSON files
A deterministic script set every insight-type layout entry to `h=3` and repacked all
`y` coordinates per section (layout-order section inference so orphan slots stay in their
visual section). **All 63 files updated.** Backend restarted to reload the registry.

---

## Before / After (verified via live headless screenshots)

| Aspect | Before | After |
|---|---|---|
| Trailing whitespace below Exec Summary | ~1,500 px void (grid inflated to 15 rows) | 0 — page ends at the last card |
| Insight card text | 3-line insights clipped at h=2 | Full text + tags visible at h=3 |
| Gap between section header and cards | 2-row hole where a removed orphan sat | None — cards sit directly under header |
| Orphan widgets | Empty cells dumped at grid bottom | Not rendered |
| Section packing (KPI/decision/forecast/theme) | Uneven, gappy | Dense and consecutive |

Verified on `sem-biz-detailed` (2 sections) and `sem-northwind-detailed`
(5 sections incl. forecast chart + projected KPIs + growth trend). Both render
end-to-end with no void, no clipping, and consistent card heights.

---

## What Was NOT Changed
Per Phase 60B constraints: no changes to the semantic parser, enterprise knowledge,
business context, decision intelligence, narrative, StoryPlan, governance, dashboard
content, widget generation, KPIs, or forecasts. The upstream bug that omits some widgets
from `schema.widgets` was left in place and handled defensively at the presentation
layer (orphan slots are simply not rendered).

---

## Regression Status
Layout/dashboard backend tests pass (`test_executive_summary`, `test_analytic_artifact`,
`test_artifact_consistency` — 41 passed). No test asserts insight-card grid height, so
the `h=2 → h=3` change is safe. The only failures in the full suite are the same
pre-existing environment issues (chinook.db path, EKL threshold, studio ModuleNotFound)
present before Phase 60B. **Zero regressions introduced.**
