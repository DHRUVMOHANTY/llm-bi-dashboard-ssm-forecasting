# Forecast Intelligence Report — v2.0 (Task 9)

## What the audit found

`query_dashboard/forecast_enrich.py::select_forecast_measures()` selects the headline metric PLUS
every `MetricRole.COUNT` measure for forecasting — with **no structural/technical exclusion at
selection time**. `metric_intelligence` deliberately keeps a fact-grain "Record Count" a legitimate
tier-2 activity count (a real, separate, documented design choice, not a bug), so it is included
in the Mamba forecast run. The only exclusion happens downstream, in
`query_dashboard/builder.py::_render_forecast_section` (a v1.2 fix, re-verified this phase) —
meaning Record Count is still FORECASTED (compute spent) even though it is correctly hidden from
the rendered dashboard.

`intelligence_layer/figures.py::_lead_forecast_metric()` — the function that chooses which
forecast leads the deck/outlook — previously returned the top tier-1-with-a-forecast measure
**immediately**, before ever consulting the Executive Metric Hierarchy classifier at all; the
classifier was only consulted in the (rarer) no-tier-1-candidate fallback branch, and even there
with no adapter. This meant an unauthored, tier-1 currency/cost metric with a forecast could win
the lead-forecast slot outright — the same root cause behind the KPI-ranking bug (see
`EXECUTIVE_KPI_SELECTION_AUDIT.md`), just for forecasts specifically.

`dashboard_intelligence/forecast_confidence.py::forecast_why()` (built in the prior phase) labels
a forecast "missing evidence" honestly but has **zero connection to the driver engine** — "why" is
computed purely from statistical signals (history length, quality label, growth %), never an
actual named `Driver` object for that metric. "Business drivers"/"business assumptions" in a
forecast's explanation is, today, a statistical proxy for evidence quality, not a literal named
business driver.

## What was fixed this phase

- **`_lead_forecast_metric()` rewritten** to consult `hierarchy_preferred_headline()` on EVERY
  candidate up front (via the unified classifier, Tasks 1/2), not just in the rare fallback
  branch — the same one deterministic ranking every other headline decision in the pipeline now
  uses, applied consistently to forecast selection too.
- **`build_figure_registry()`/`build_semantic_intelligence()`** now thread the Narrative Adapter
  through to `_lead_forecast_metric()`, so when EKL authoring is available, the forecast lead
  benefits from real business importance, not just metric_intelligence's raw tier.

## What was NOT changed (a real, diagnosed limitation, not silently left unexplained)

- **Record Count is still forecasted upstream** (compute spent, then hidden at render time) —
  moving the exclusion earlier, into `select_forecast_measures()` itself, is a safe, bounded
  follow-up not implemented this phase (the render-time exclusion already fully satisfies the
  mission's literal requirement — "never make Record Count the executive forecast" — since it
  never reaches the executive surface; this is a compute-efficiency improvement, not a
  correctness gap).
- **Forecast "why" still has no driver-engine connection** — wiring an actual named `Driver` object
  into `forecast_why()`'s business-assumptions field requires resolving the forecast's metric
  against `bundle.drivers` at forecast-build time, a genuine, bounded follow-up not attempted this
  phase to avoid touching two independently-tested modules (`forecast_confidence.py` and
  `driver_engine`) in one pass without dedicated new test coverage for the join.
- **Strategic vs Exploratory classification** (`classify_forecast_type()`, built last phase) was
  re-verified this phase — still working, still deterministic from quality/growth-percent signals,
  unaffected by this phase's changes.

## Live verification

`qa_engine`'s `forecast_explanation` check (built last phase, re-run this phase): 13/14 pass, 1
correctly `n/a` — unchanged from the prior baseline, confirming no regression from this phase's
`_lead_forecast_metric()` rewrite. Full regression clean (established 4-baseline-failure state).
