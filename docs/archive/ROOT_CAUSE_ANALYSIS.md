# Root Cause Analysis

One entry per mismatch class found in `COHERENCE_MATRIX.md`, each traced to a specific module,
function, and reason — verified by direct code reading plus live introspection (not inferred).

## Mismatch 1 — `registry.lead_forecast_metric` diverges from `ca.metric` (LPG, CRM, Finance, Manufacturing)

**Responsible module/function**: `intelligence_layer/figures.py::_lead_forecast_metric`, called from
`build_semantic_intelligence` (`intelligence_layer/__init__.py` line ~213) — **before**
`ca.evidence_coverage` exists and **before** `ca.metric` is computed (Phase 28, vs. Phase 59A for
`ca.metric`).

**Reason class**: missing propagation (structural/ordering), compounded by a narrow candidate pool.

**Mechanism, precisely traced for each of the 4 affected domains**:
- **Finance**: `registry.lead_forecast_metric = "Revenue"`, `ca.metric = "Revenue Growth"`. Both are
  real, legitimate tier-1 candidates — `_lead_forecast_metric` picked the pre-Production-Integration
  default (Revenue) because it never received `evidence_coverage`; `ca.metric` picked Revenue
  Growth because the Production Integration sprint's evidence-aware same-class scoring correctly
  identified it as the stronger candidate. This is a genuine "the two computations answer the
  question differently because one has richer inputs" case.
- **LPG, CRM, Manufacturing**: `registry.lead_forecast_metric = "Record Count"` in all three —
  traced live for Manufacturing (`intelligence_layer/figures.py`): `select_forecast_measures`
  (`query_dashboard/forecast_enrich.py`) calls `build_context()` **without an adapter**, seeding the
  forecast candidate pool as `[ctx.headline, *count_role_metrics][:4]`; for Manufacturing this
  collapses to a single-entry pool, `{"Record Count": ...}` (confirmed live:
  `intel.forecasts.keys() == ['Record Count']`). `_lead_forecast_metric` then finds no tier-1
  candidate in that pool, tries its `non_structural` fallback (which correctly excludes Record Count
  by name-pattern), finds nothing left, and falls through to its final, honest last-resort line —
  `return next(iter(forecasts))` — returning Record Count anyway because it was the only candidate
  ever offered. **The bug is upstream of `_lead_forecast_metric` itself**: the forecast candidate
  pool it's asked to choose from was never given a real business metric to choose in the first
  place, because the pool-builder (`select_forecast_measures`) uses an adapter-less,
  bundle-less, doubly-degraded `build_context()` call that predates the Executive Metric Hierarchy
  entirely.

**Downstream blast radius**: `registry.lead_forecast_metric` feeds `driver_engine`/`risk_engine`/
`recommendation_engine`'s default lead-metric fallback (Phase 28, before `ca.metric` exists) AND
`decision_layer_block` (dashboard + memo + presentation, identically) AND
`presentation_builder._build_forecast_slide`'s direct read. One wrong value, six consumers.

## Mismatch 2 — KPI tile row excludes `ca.metric` (CRM, Manufacturing)

**Responsible module/function**: `dashboard_intelligence/section_planner.py::plan_kpis`.

**Reason class**: legacy compatibility — this function predates Phase 67A (the Executive Metric
Hierarchy classifier `hierarchy_preferred_headline`/`classify_metric` this whole audit concerns) and
was never retrofitted to consult it. It runs its own, wholly separate eligibility filter: excludes
`MetricRole.PER_UNIT`, `RATIO_RAW`, `OTHER`; demotes tier-4 currency/volume measures and tier-3+
vanity counts; excludes name-pattern Structural/Technical metrics. Then orders survivors by
`ranking.rank()` (raw `metric_intelligence` importance, not Business Importance Score).

For CRM, "Customer Lifetime Value" and for Manufacturing "Wip Inventory Turns" are excluded by one
of these role/tier filters (not traced to the exact single filter clause per metric — both are
plausible candidates for the `PER_UNIT`/`RATIO_RAW` exclusion or a tier-based demotion — but the
decisive fact, verified live, is that neither appears anywhere in `ranking.rank(primary)`'s
eligible set for its domain, regardless of what any headline-selection gate says).

**Why only 2 of the 4 lead_forecast_metric-mismatched domains**: LPG's `ca.metric` ("Dispatch
Volume") and Finance's ("Revenue Growth") both happen to pass `plan_kpis`' independent filter and
appear in their respective KPI rows — not because any code coordinates the two mechanisms, but
because both mechanisms independently rank these two metrics highly enough by their own separate
rules. This is coincidence, not correctness by design — nothing guarantees it holds for a domain not
in this 14-domain sample.

## Mismatch 3 — Primary chart / forecast section diverge from `ca.metric` (Finance only)

**Responsible module/function**: `dashboard_intelligence/widget_planner.py::build_context`, called
without `bundle`/`evidence_coverage` from `query_dashboard/builder.py:155` (charts) and without even
`adapter` from `query_dashboard/forecast_enrich.py:53` (forecast candidates).

**Reason class**: implementation gap (missing propagation) — this is the SAME
`hierarchy_preferred_headline` gate the canonical `ca.metric` uses, just invoked with strictly less
information. For Finance, `ctx.headline` resolves to "Revenue" (the pre-integration default,
matching `registry.lead_forecast_metric` exactly, since neither computation has evidence_coverage)
while `ca.metric` resolves to "Revenue Growth". This is a **narrower, single-cause version of
Mismatch 1** — same class of gap (missing `evidence_coverage`), different call site.

## Renderer-limitation findings (not metric mismatches — a separate category)

4 domains (LPG, CRM, Chinook, Manufacturing) render no chart widget for at least one of
chart/forecast; Superstore renders no forecast widget; HR's decisionLayer renders no cards at all
(drivers/risks/recommendations all empty, `forecastOutlook` absent). These are **not** traced to
any headline-selection code — they render nothing because the upstream engines
(`risk_engine`/`recommendation_engine`/chart-reachability logic) found nothing material or no
reachable dimension for that specific dataset, a data-dependent outcome unrelated to which metric
is "the headline." Classified separately in `RENDERING_COHERENCE_AUDIT.md`'s issue taxonomy so they
are not conflated with the real mismatches above.
