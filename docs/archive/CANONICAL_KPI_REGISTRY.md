# Canonical KPI Registry

Mission: KPI Picker Integration Fix. Covers Steps 4–6, 10 — the new single-source architecture.

## Architecture — now matches the mission's own diagram exactly

```
Dataset
  ↓
Canonical Analysis → Figure Registry → Semantic Registry
  ↓
Dashboard  (query_dashboard.builder._kpi_widget — persisted to _REGISTRY, on disk)
  ↓
KPI Picker  (reads the SAME persisted schema — GET /api/dashboard/{id}/picker)
```

Never `Dataset → Dashboard` and a separate `Dataset → Picker` (the old, now-removed shape).

## The new resolution, in two layers

1. **Canonical baseline** (`_picker_baseline_from_schema`, `services/backend/api/dashboard.py`)
   — scans `schema["widgets"]` for every `type == "kpi"` entry and reads its already-computed
   `metric`/`title`, `semanticType`, `unit` straight off the widget (falling back to
   `classify_semantic_type(name)` only if an old, pre-Sprint-1 widget lacks `semanticType`).
   This is the dashboard's own already-rendered output — it is *always* present whenever the
   dashboard has KPI cards, because reading `_REGISTRY`'s persisted schema has no external
   dependency at all. **This is what makes "never zero when KPI widgets already exist"
   (Step 6) an actual guarantee, not a best-effort.**
2. **Best-effort enrichment** (`_picker_enrichment`, via the new shared `_resolve_dashboard_source`)
   — the fuller measure catalogue (including KPIs the dataset has but the dashboard hasn't added
   as a widget yet), from whichever source is currently resolvable (`_SEM_DASHBOARDS` cache or a
   CSV `Dataset` row). This layer is additive only: it can only add MORE names on top of the
   canonical baseline, via `by_name.setdefault(...)` — it can never remove or hide a KPI the
   baseline already proved exists, and its own failure (the exact failure mode that broke the
   picker before) is now caught and logged, never allowed to blank the response.

## Step 5 — semantic metadata, unchanged rendering

Each KPI's badge continues to come from the same Semantic Registry classification introduced in
Analytics Quality Sprint 1 (`semantic_registry.classify_semantic_type`) — this fix changed WHERE
the classification is read from for the canonical baseline (straight off the already-classified
widget, since `_kpi_widget` already stamps `semanticType`/`unit` when it builds the card), not
HOW a KPI is classified. Payroll Cost → currency (₹), Employee Attrition Rate → percentage (%),
Performance Rating → score (★), Record Count → count (#) — identical to before.

## Step 6 — count semantics, precisely defined

`kpiCount` counts **distinct metrics**, not widget instances. Live-verified on
`sem-hr-data-423465-medium`: the dashboard renders 2 `type: "kpi"` **widgets** —
`kpi_payroll_cost` (title "Payroll Cost") and `forecast_outlook_proj_payroll_cost` (title
"Projected Payroll Cost (per month)") — but both carry `"metric": "Payroll Cost"`. The picker
correctly reports this as **one** selectable KPI ("Payroll Cost"), because offering the same
underlying metric twice in a search-and-select picker would be wrong, not because of a counting
bug. This was confirmed by direct inspection of the raw widget JSON, not assumed — see
[KPI_PICKER_REGRESSION_REPORT.md](KPI_PICKER_REGRESSION_REPORT.md) for the full domain-by-domain
table this produced.

## What did NOT change

- `query_dashboard/builder.py::_kpi_widget` / `_chart_widget` / `_forecast_widget` /
  `_table_widget` — called, never edited. Dashboard generation's own KPI rendering is untouched.
- `semantic_registry` (Sprint 1) — called read-only, exactly as before.
- Ranking, forecasting, decision layer, business plausibility, executive QA, analytics
  evaluation, narrative, presentation, memo — none opened.
