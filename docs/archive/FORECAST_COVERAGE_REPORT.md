# Forecast Coverage Report

## Before → After

| | Before | After |
|---|---|---|
| Overall | 25/179 (14.0%) | 166/179 (92.7%) |
| Domains at 100% | 0/14 | 11/14 |

## Root cause (see `EVIDENCE_ROOT_CAUSE.md` for full detail)

`query_dashboard/forecast_enrich.py::select_forecast_measures` capped the forecast candidate list
at 4 and restricted it to the headline + `MetricRole.COUNT` measures — a deliberate "worth
forecasting" heuristic, not a technical limit. `ForecastOrchestrator.get_forecasts` →
`connector_forecasting.forecast_semantic` is additivity-agnostic; it will attempt a forecast for
any named measure and reports its own `reason` when it can't.

## Fix

`evidence_coverage/engine.py::build_evidence_coverage` calls the SAME `ForecastOrchestrator.
get_forecasts` for every ranked candidate up to a cap of 25 (covers every canonical domain's full
candidate count), stored in the new `EvidenceCoverage.by_metric[name].forecast` field — a side
channel, never merged into the render-facing `forecasts` dict `query_dashboard/builder.py` reads
(see `EVIDENCE_ROOT_CAUSE.md`'s rendering-hazard section for why that separation is required).

## Where it still doesn't reach 100%, and why (no fabrication — genuine reasons only)

| Domain | Coverage | Explanation |
|---|---|---|
| Superstore | 0/7 (0%) | **Every** candidate, including the current headline (Sales), returns `"no series produced"` from `connector_forecasting.forecast_semantic`. This is a pre-existing data/connector limitation — Superstore's own historical dashboard already showed no working forecast section before this sprint (`Confidence: 0.00` on both Sales and Record Count in the Headline Ranking Audit's own capture). Not a regression; not fixed here (fixing the connector-level cause is outside "expand which KPIs we ask for," which is this sprint's scope). |
| Northwind | 10/15 (66.7%) | 5 candidates (identifiers, near-static reference columns such as `Reorder Level`, `Units In Stock`) do not produce a usable time series. Genuine "figure generator limitation" per-candidate, not a coverage gap in the new selection logic — these were never candidates the narrow selector considered either. |
| Chinook | 4/5 (80%) | 1 candidate fails to produce a series (a low-cardinality/sparse Chinook measure). |

Every other domain (11/14) reaches 100% forecast coverage — every ranked candidate, including
every previously-never-attempted Operational/ratio measure (Pump Efficiency, OTIF, Route
Efficiency, Machine Availability, and all their peers), now has either a real forecast or a
concrete, engine-reported reason it doesn't.

## Verified: no rendering change

`query_dashboard/builder.py::_render_forecast_section` still receives the SAME, unexpanded
`forecasts` dict it always has (`select_forecast_measures`'s cap-4/COUNT-only selection is
byte-identical — not touched by this sprint). Confirmed live: Retail's `ca.forecasts` (the exact
dict the dashboard's Forecast & Outlook section renders from) still contains exactly 2 entries
(`Revenue`, `Record Count`) after this sprint's change — the same 2 it had before, not the 12 the
new evidence-coverage side channel separately computed. Live regeneration of all 14 domains
before/after this change also shows identical headline selection (`EVIDENCE_COVERAGE_REPORT.md`).
