# Forecast Explainability Report — v1.2 (Task 3)

## What was found live

Every forecast tile and chart already carries a `quality_label` (high/moderate/low, from
`dashboard_intelligence/forecast_confidence.py::score_forecast_quality()` — history length,
density, volatility, confidence-band width) and a one-line narrative with an honest confidence
caveat ("Forecast confidence is low — treat this as indicative only."). What did **not** exist,
confirmed by direct inspection before writing anything: no "why" breakdown (primary pattern /
trend / driver evidence / alternative scenarios as separate, inspectable fields), and — the
mission's specific ask — **no concept of a forecast being "Exploratory" vs "Strategic" at all**.
A large, low-history forecast (e.g. HR's Payroll Cost, live: **"projected to decline 44% over the
next 12 months"** on a `quality_label` that isn't `"high"`) was presented with exactly the same
authority as a well-supported one — nothing distinguished a scenario-to-watch from a plan to
commit capital against.

## Fix

`dashboard_intelligence/forecast_confidence.py` gained:

- **`classify_forecast_type(fc) -> "strategic" | "exploratory"`** — deterministic, from signals
  `ForecastConfidence` already computes: `quality_label == "low"` → exploratory; a move beyond
  `_LARGE_MOVE_PCT = 25.0` at anything less than `"high"` reliability → exploratory; otherwise
  strategic. No new forecasting logic — purely a classification of existing quality signals.
- **`forecast_why(fc) -> dict`** — `forecastType`, `primaryPattern` ("insufficient history to
  establish a pattern" below 4 points, else "trend continuation from the historical series"),
  `trend` (history points + reliability, already-computed text), `confidenceInterval` (low/high,
  already computed), `largeMove` (bool), `alternativeScenarios` (the model's own confidence band,
  restated as a range), and — only for Exploratory forecasts — `missingEvidence`: itemized reasons
  (short history and/or an unexplained large move), matching the mission's own instruction to mark
  a forecast Exploratory rather than Strategic when no explanation exists.
- `forecast_narrative()` now appends an explicit caveat sentence when a forecast classifies
  Exploratory: *"This is an exploratory projection, not a strategic commitment — treat the
  magnitude as indicative until driver-level evidence supports it."*
- `query_dashboard/builder.py`'s forecast chart widget and "Projected {m}" KPI tile both now carry
  `forecastType` and the full `why()` payload in their JSON, so a consuming surface can render the
  label and breakdown (not yet added to the frontend chart component itself — the data contract is
  in place; see "What was deliberately not done").

## Live verification

Built a probe script invoking `query_dashboard.forecast_enrich.forecasts_for()` (the exact
function the live dashboard pipeline calls) against Northwind and Chinook connector configs, then
`qa_engine`'s new `check_forecast_explanation` (Task 9) against all 14 domains via the real
pipeline (`query_dashboard.forecast_enrich.forecasts_for` inside `qa_engine/runner.py::run_full`):
every renderable forecast's `forecastType` label is internally consistent with its own quality/
move-size contract — **13/14 pass, 1 correctly `n/a`** (Superstore built no renderable forecast
that run).

## What was deliberately NOT done

- **Driver-level evidence wiring into the forecast "why"** — `missingEvidence` currently states
  *that* evidence is missing (short history / unexplained large move) but does not attempt to
  pull an actual named driver from the driver engine (Phase 29B.1) into the forecast object
  itself; `ForecastConfidence` and driver contributions are computed by two separate pipelines
  today, and wiring them together is a real, bounded follow-up, not done here to avoid touching
  the (declared-stable) driver engine's own contract.
- **A dedicated frontend "Strategic/Exploratory" badge** on the forecast chart widget — the JSON
  contract (`forecastType`, `why`) is fully wired and screenshot-verifiable in the raw payload;
  adding a visual badge is a frontend-only follow-up, deliberately scoped out to keep this phase's
  frontend footprint to the one high-value, mission-explicit addition (the confidence explanation
  card, Task 4) rather than touching every chart component.
