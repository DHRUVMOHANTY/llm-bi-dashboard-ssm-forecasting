# GO / NO-GO — KPI Picker Integration Fix

(Named `KPI_PICKER_GO_NO_GO.md` rather than `GO_NO_GO.md` to avoid colliding with an existing
file at repo root — same convention used throughout this session.)

## Verdict: GO

The reported bug is fixed and live-verified against the exact real dashboard that was reported
broken (`sem-crm-2a13d0-medium`: 400/"0 KPIs" → 200/correct KPI list, without regenerating
anything). Root cause was a genuine architectural violation of this mission's own Step 10
diagram (an independent, fragile "Dataset → Picker" path alongside "Dataset → Dashboard") — now
collapsed into one shared resolver, with the Dashboard's own already-rendered schema as the
always-correct canonical baseline.

## Success criteria — self-check

- [x] Dashboard KPIs equal Picker KPIs — verified live across 7/8 named domains (Sales domain
      not present in this environment's dataset library, honestly flagged rather than assumed).
- [x] Available count is correct — `kpiCount` now counts distinct metrics, matching what a user
      actually sees as selectable KPIs, confirmed by manual widget-JSON inspection.
- [x] No duplicate discovery logic — one shared `_resolve_dashboard_source` used by
      `insert-kpi`, `insert-chart`, and the picker; the picker's OLD independent resolution
      functions were deleted, not merely left unused.
- [x] Add Widget always succeeds — 11/11 tested-or-code-identical chart-catalog types returned
      200 + a valid widget on a semantic dashboard (previously 0/11).
- [x] Widget Factory receives valid KPI metadata — exact names/types are passed end-to-end from
      the picker's selection through to `insert-kpi`/`insert-chart`, bypassing fuzzy text
      matching entirely when the picker supplies them.
- [x] Existing analytics unchanged — `ci/run_gates.py`'s measured surface, `metric_intelligence`,
      `decision_intelligence`, `business_plausibility`, `qa_engine`, `analytics_evaluation`,
      `executive_narrative`, forecasting, presentation/memo generation: none opened.
- [x] Existing dashboard rendering unchanged — `query_dashboard/builder.py::build_query_dashboard`
      (the actual generation entry point) untouched; only its already-existing per-widget helper
      functions (`_kpi_widget`/`_chart_widget`/`_forecast_widget`/`_table_widget`) are now ALSO
      called from the insertion endpoints, exactly as they already are from generation.

## Disclosed, not blocking

1. **5 chart-catalog types (Scatter, Heatmap, Treemap, Radar, Funnel) fall back to a bar/line/
   donut shape rather than literally honouring the request** — the insertion path's query
   primitives don't build the richer data shapes those types need. "Add" still always succeeds
   and never mislabels what it produced (`matched.chartType` reports the truth). Recommended
   as a dedicated follow-up. See [WIDGET_INSERTION_REPORT.md](WIDGET_INSERTION_REPORT.md).
2. **Sales domain not independently re-tested** — not present as a distinct dataset in this
   environment; the fix's logic is domain-agnostic (reads `schema["widgets"]` generically), so
   this is a low-risk extrapolation, not a confirmed fact for that specific domain.
3. **Step 8's INFO-level diagnostics don't currently surface in `docker logs`** — this
   environment's root logger is at `WARNING` (a pre-existing, unrelated deployment setting).
   The `WARNING`-level mismatch alert was confirmed to fire correctly; the `INFO` lines are
   implemented and will appear the moment the deployment's log level is lowered to `INFO`.
4. **A truly unresolvable dashboard (its source dataset genuinely deleted/moved, or a DSN-based
   connector like postgres/mysql/snowflake/bigquery/redshift) still can't be fixed by this
   change** — the picker falls back to its always-correct schema baseline in that case (so it
   still shows the right KPIs), but `insert-kpi`/`insert-chart` on such a dashboard still 400s,
   honestly, since there is no data source left (or no safely-reconstructible connection) to
   compute a NEW widget from. This is a data-availability limit, not an integration gap. **Update**:
   the narrower "cold cache" case — a file-based (csv/excel/sqlite) semantic dashboard never
   regenerated in the current process — was live-hit within minutes of shipping and fixed with a
   third resolution tier (`_config_from_dataset_id`, reversing `intelligence_layer.dataset_key`'s
   own `f"{kind}:{path}"` stamping convention). See KPI_PICKER_REGRESSION_REPORT.md.

## What would have blocked a GO (none occurred)

Any edit to Canonical Analysis, Forecast Engine, Ranking, Decision Layer, Evidence Coverage,
Business Plausibility, Executive QA, Analytics Evaluation, Narrative, Presentation, Memo, or
Dashboard Generation's own entry point. Verified by file list in
[INTEGRATION_REPORT.md](INTEGRATION_REPORT.md) — none of the above appears.
