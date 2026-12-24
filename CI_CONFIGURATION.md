# CI Configuration

## What runs

`.github/workflows/ci.yml`, triggered on push/PR to `main`, one job (`backend-tests`):

1. Spin up `postgres:15-alpine` and `redis:7-alpine` as GitHub Actions service containers
   (health-gated, matching `docker-compose.yml`'s own healthcheck commands).
2. Install `services/backend/requirements.txt`.
3. `python -m pytest tests/ -q --junitxml=pytest-results.xml` — the full backend suite.
4. `python ci/run_gates.py --out ci_gate_result.json` — the regression gate (below).
5. Upload both result files as build artifacts, always (even on failure), so a failed run's
   detail is inspectable without re-running locally.

The job fails (non-zero exit propagates from either step) on a test failure or a gate failure.

## What `ci/run_gates.py` actually does

For each of the 14 canonical domains (`analytics_evaluation.dashboard_loader.CANONICAL_DOMAINS`,
reused verbatim — the same domain set every mission this whole project has used):

1. Generate a fresh full package (`studio_session.orchestrator.create_session` +
   `apply_message("build the full package on the key business story")`) — plain synchronous code,
   deliberately not wrapped in any `async def`.
2. Score the resulting dashboard via the platform's own existing `analytics_evaluation.scorecard.
   score_dashboard` — not a reimplementation.
3. Read `ca.plausibility.confidence_score` (Business Plausibility, computed inside
   `_build_canonical_analysis` as part of normal generation — no separate call needed).
4. Compute decisionLayer coherence and evidence ownership directly from `bundle.drivers`/`risks`/
   `recommendations_v2` and `decision_layer.engine.decision_layer_block`'s output, using the exact
   definition RFC-001/RFC-003 established (a domain is coherent if every populated field agrees
   with `ca.metric`; empty is N/A, never a mismatch).
5. Separately, via its own `asyncio.run()` call for that domain: run Executive QA
   (`qa_engine.runner.run_full`) and record its verdict pass rate and traceability pass rate.

Aggregated into 7 platform-wide metrics, compared against `ci/baseline_benchmark.json`, and the
run fails if any gated metric is below its `min_allowed` (or above `max_allowed` for Money Bias).

## A real bug this script's own development caught — worth documenting precisely

First implementation ran `_run_domain` as a single `async def` calling both generation and QA.
Every domain after the first failed silently: `studio_session.orchestrator.apply_message` calls
`asyncio.run(build_semantic_intelligence(...))` internally to bridge into the async intelligence
layer, and Python's `asyncio.run()` cannot be nested inside an already-running event loop — it
either raises or (observed here) produces a `RuntimeWarning: coroutine ... was never awaited` and
silently returns an incomplete result. Fixed by splitting generation (plain sync, no active loop)
from QA (genuinely async, gets its own `asyncio.run()` call *after* generation returns) — documented
in the script's own module docstring so a future editor doesn't reintroduce the nesting.

A second bug, in the script's coherence *formula* rather than its async structure, was also caught
before publishing: the first passing-looking run reported `decisionLayerCoherencePct: 71.4` against
a required 100.0, which looked like a real regression. It wasn't — the script had conflated
`registry.lead_forecast_metric` (a field RFC-003 deliberately never touches, Item 2's own
still-open gap) with the fields `decisionLayer` coherence is actually defined over
(`drivers`/`risks`/`recommendations_v2`/`forecastOutlook`). Corrected; the gate now reports 100.0,
matching the certification's own live measurement exactly. Both bugs and their fixes are recorded
here in full rather than silently corrected, per this mission's own "if it looks like an analytics
change, stop and report it" instruction — in both cases the "change" was in validation tooling
that had not yet been proven correct, not in the platform.

## Standalone scripts in `ci/` — not wired into the automated gate

Two additional scripts live in `services/backend/ci/` but are **not** called by `.github/workflows/ci.yml`
and are **not** part of the automated pass/fail gate above. Documented here so they aren't mistaken
for CI steps:

- **`package_consistency_audit.py`** (added 2026-07-21/22) — the script behind the Full Package vs.
  Single Artifact Consistency Audit. Run manually (`python ci/package_consistency_audit.py`); writes
  `ci/package_consistency_result.json`. Read-only — compares a full-package build against each
  artifact generated standalone and reports divergence. Good candidate for wiring into the gate as
  a proper regression check once its output format is stabilized; not done here since that's a
  scoping decision, not a documentation fix.
- **`picker_smoke_test.py`** — a dev script from the KPI Picker Integration Fix investigation. It
  references function names (`_picker_options_semantic`) that no longer exist after the fix landed
  (the picker endpoint was rewritten around `_picker_baseline_from_schema`/`_picker_enrichment`).
  **Stale and currently broken if run** — flagged here rather than silently left for someone to
  trip over; low priority to delete or rewrite since it was never wired into anything.

## Known scope limitation — no GPU in standard CI runners

`transformer` and `forecasting` require an NVIDIA GPU (`docker-compose.yml`'s `deploy.resources.
reservations.devices`). Standard GitHub-hosted runners don't have one. This CI job runs the
deterministic reasoning layer directly against Postgres/Redis service containers — it does not
start the `transformer`/`forecasting` containers at all, and does not go through `docker-compose`
for the backend under test (`pip install` + direct `pytest`/script invocation instead). Forecast-
dependent checks degrade to "not applicable" exactly as they do today whenever the forecasting
service is unreachable — a pre-existing, already-non-fatal degradation path
(`docs/archive/PRODUCTION_READINESS.md`), not a CI-specific workaround. A self-hosted GPU runner
(`runs-on: [self-hosted, gpu]`, with the workflow's service containers swapped for a real
`docker compose -f docker-compose.yml up -d`) would additionally exercise live Mamba forecasting —
not implemented here, since no such runner was available to build or test against this session.

## What was and was not actually run

`ci/run_gates.py` and the full backend pytest suite were both run live, locally, against the
running `aibi_backend` container this session — `docs/archive/PHASEA_REGRESSION_REPORT.md` has the
results. The GitHub
Actions workflow file itself was **not** executed by an actual GitHub Actions runner (no GitHub
remote / Actions environment was available in this session) — it is delivered as reviewed,
believed-correct configuration, not as a config with a green run to point to. This is stated
plainly so "CI is configured" is not conflated with "CI has been proven to pass in GitHub's own
environment."
