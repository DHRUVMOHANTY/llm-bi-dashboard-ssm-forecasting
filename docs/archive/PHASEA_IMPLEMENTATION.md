# Phase A — Production Hardening: Implementation Report

Operational hardening only. No Executive Metric Hierarchy, ranking, EvidenceCoverage, Decision
Layer, Driver/Risk/Recommendation Engine, Widget/KPI Planner, forecast algorithm, Analytics
Evaluation, Executive QA logic, dashboard/memo/presentation rendering, Business Plausibility,
prompt generation, or Canonical Analysis file was modified. Every file touched is listed below,
grouped by task, with the reason it qualifies as operational rather than analytical.

## Task 1 — `EKL_NARRATIVE_ADAPTER` scoped lifetime

**Files**: `enterprise_knowledge/context/narrative_adapter.py` (new `narrative_adapter_enabled()`
context manager, added, nothing existing changed), `enterprise_knowledge/context/__init__.py`
(export added), `qa_engine/runner.py` (`run_full` and `run_columns_only` now use the context
manager instead of an unscoped `os.environ[...] = "true"` assignment), `knowledge_audit/
fallback_check.py` (same change), `tests/test_narrative_adapter_54b.py` (6 new tests).

**Why this is operational, not analytical**: `EKL_NARRATIVE_ADAPTER` is a feature flag that gates
whether the Narrative Adapter is *available* to be consulted — it does not change what the adapter
says, what the evidence engines compute, or what any renderer produces. The bug fixed here was
*process isolation*: the flag was being left on permanently for every later caller sharing the
process, when it should only be on for the duration of the one QA/audit run that needed it. Every
QA/audit result computed *while the flag was already correctly on* (`force_enabled=True` is passed
explicitly at both `qa_engine.runner.run_full` call sites, independent of the global flag) is
unaffected by this fix — this changes lifetime, not behavior, for the call sites that made the
mutation in the first place.

**Implementation pattern**: identical in shape to the one already correct and precedented
elsewhere in this codebase — `enterprise_knowledge/evaluation/benchmark.py::_ekl_enabled`, a
`@contextmanager` that saves the prior environment value, sets the flag, and restores the prior
value (or removes the key entirely if it was previously unset) in a `finally` block. Applied here
to `EKL_NARRATIVE_ADAPTER` for the first time. Exception-safe (restoration happens in `finally`,
proven by `test_exception_safe_restores_on_error`) and nested-safe (an inner call's exit restores
exactly what the outer call had set, proven by `test_nested_safe_inner_exit_does_not_clobber_
outer`).

**Verified live**: the exact contamination `ARCHITECTURE_CERTIFICATION.md` reported (Marketing's
`ca.metric` flipping from `"Ad Spend"` to `"Customer Acquisition Cost"` when `EKL_NARRATIVE_ADAPTER`
leaked from a prior QA call) no longer occurs — `services/backend/ci/run_gates.py`, built for Task
4, runs generation and QA back-to-back in the same process for all 14 domains and reproduces the
certification's exact clean baseline numbers (`PHASEA_REGRESSION_REPORT.md`).

## Task 2 — Application health checks

**File**: `docker-compose.yml`. Added `healthcheck:` blocks to `backend` (curl against the
already-existing `/health` FastAPI route — no new endpoint needed), `frontend` (wget spider against
`/`, since Next.js's dev server has no dedicated health route and none was added — out of scope,
would be a rendering-layer change), `transformer`, and `forecasting` (curl against each service's
already-existing `/health` route). `postgres` and `redis`'s healthchecks are untouched. `frontend`'s
existing `depends_on: - backend` was upgraded to `condition: service_healthy` now that `backend`
has a healthcheck to depend on — completing an edge that already existed, not adding a new one.
GPU services get a 120s `start_period` (model load time), `backend`/`frontend` get shorter windows.

## Task 3 — Immutable production deployment

**File**: `docker-compose.prod.yml` (new, standalone — `docker-compose.yml` is byte-for-byte
unmodified beyond Task 2's healthcheck additions, and the development workflow — bind-mounted
source, hot reload, `npm run dev` — is unchanged and remains the default `docker compose up`
target). The production file removes every source bind mount (`./services/backend:/app`,
`./services/frontend:/app`, plus the anonymous `node_modules`/`.next` volumes), runs `uvicorn`
without `--reload` (multiple workers instead), and runs the frontend via `npm run build && npm run
start` instead of `npm run dev`. Every container in this file runs exactly the image that was
built — no host filesystem is mounted over any application code path. Chosen as a complete,
standalone file rather than a Compose override merged via `-f base -f prod`: Compose's merge
semantics for list-valued keys like `volumes` are target-path-based, not a wholesale replace, and
get "remove the dev bind mount entirely" wrong in ways that are easy to miss in review — an
explicit, complete file has no such ambiguity. Full usage: `DEPLOYMENT_GUIDE.md`.

## Task 4 — CI / CD

**Files**: `.github/workflows/ci.yml` (new), `services/backend/ci/run_gates.py` (new),
`services/backend/ci/baseline_benchmark.json` (new). Runs the backend pytest suite, then a
regression gate that regenerates all 14 canonical domains and re-runs Executive QA, Business
Plausibility, and Analytics Evaluation against them, comparing the results to a checked-in
baseline and failing the pipeline if any gated metric crosses its recorded floor/ceiling. Full
detail, including a real bug this task's own development caught and fixed (an `asyncio.run()`
nesting error, unrelated to Task 1): `CI_CONFIGURATION.md`.

## Task 5 — Benchmark reproducibility

**Files**: `services/backend/benchmark_provenance.py` (new), `tests/test_benchmark_provenance.py`
(new, 13 tests). A small, additive module — `stamp()` — that records verbosity, generation method,
dataset fingerprint, engine version, and benchmark version for one benchmark run. Not wired into
any existing benchmark script (that would mean rewriting `RFC003_BENCHMARK.md`'s or
`FINAL_BENCHMARK.md`'s own generation code, out of this hardening mission's scope); a future
benchmark opts in by calling `stamp()` explicitly. `verbosity` and `benchmark_version` are required
keyword arguments with no default — omitting either is a `TypeError`, not a silent gap. Full
detail: `BENCHMARK_REPRODUCIBILITY.md`.

## A methodology note surfaced by this mission's own work, not a Task

While validating Task 4's gate script, an unrelated bug was found and fixed in the script's *own*
logic (not in any production code): it initially conflated `registry.lead_forecast_metric`
(Repair Priority Item 2's still-open, out-of-scope gap) with the `decisionLayer` coherence RFC-003
actually achieved (100%, measuring `drivers`/`risks`/`recommendations_v2`/`forecastOutlook` only).
This produced a false 71.4% "regression" reading on the first run, caught and corrected before any
report was published — `PHASEA_REGRESSION_REPORT.md` documents this as a validation-tooling bug, explicitly
not a platform regression, per the mission's own instruction to "stop and report" anything that
looks like an analytics change before proceeding.
