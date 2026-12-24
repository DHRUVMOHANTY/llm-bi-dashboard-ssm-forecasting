# Production Readiness

## Determinism

No LLM in the core reasoning path — confirmed by re-reading `studio_session/orchestrator.py`'s own
module docstring ("No LLM and no new cognition: this is pure orchestration of engines already
built") and by the `_safe_build_*` pattern used pervasively across `intelligence_layer`,
`driver_engine`, `risk_engine`, `recommendation_engine`, `evidence_coverage` — every engine is a
deterministic function over already-fetched query results. Mamba forecasts are seeded (documented in
memory: Phase 30, seed 1337).

**Qualified**: `ARCHITECTURE_CERTIFICATION.md`'s Defect 1 (`EKL_NARRATIVE_ADAPTER` process-global
contamination) is a real, live-confirmed determinism violation *within a single long-lived process*
— the same dataset can produce a different headline metric depending on unrelated prior requests in
that process, if QA or `knowledge_audit` tooling ever runs there. Under today's verified deployment
topology (QA/`knowledge_audit` never imported by the live API layer), this does not affect live
traffic — but "deterministic" as an unqualified platform-wide claim is not fully true; it is true
*for the live-serving code path specifically, as currently wired*.

## Reproducibility

Every RFC this session re-verified its own claims via fresh, live regeneration rather than trusting
cached results (an explicit discipline, not incidental) — RFC-001, RFC-003, and this certification
all independently confirmed the same decisionLayer/evidence-ownership figures on repeat runs. This
certification's own before/after comparison (contaminated interleaved run vs. isolated clean run) is
itself a reproducibility test the platform passed for the code paths involved (isolated regeneration
of the same domain from the same source data produces the same `ca.metric`, confirmed 3x for
Marketing in `ARCHITECTURE_CERTIFICATION.md`'s repro).

**Qualified** by the same verbosity finding (`FINAL_BENCHMARK.md`): the `PACKAGE` action's
hardcoded `detailed` verbosity means a caller cannot reproduce the specific `medium`-verbosity
artifacts `Production Integration`'s original benchmark relied on via the same code path used
everywhere else this session — a real, if narrow, reproducibility gap for that one entry point.

## Docker / deployment topology

`docker-compose.yml` (read in full this session): 6 services — `postgres` (15-alpine), `redis`
(7-alpine), `backend` (FastAPI), `frontend` (Next.js), `transformer` (GPU, Mamba/flan-t5), and
`forecasting` (GPU). Healthchecks exist for `postgres` and `redis` (`pg_isready`/`redis-cli ping`,
10s interval, 5 retries) and `backend` correctly `depends_on` both with `condition: service_healthy`
— proper startup ordering for the data layer. **No healthcheck exists for `backend`, `frontend`,
`transformer`, or `forecasting` themselves** — an orchestrator (Docker Swarm/Kubernetes) would have
no way to detect a hung-but-still-running app process in any of the four application-layer
containers. `restart: unless-stopped` is set on every service (basic crash resilience, no health-
aware restart).

**A more significant finding**: `backend` and `frontend` mount source code directly from the host
(`./services/backend:/app`, `./services/frontend:/app`) rather than baking it into the built image.
This is the exact mechanism this whole multi-session project's own memory has repeatedly worked
around ("Docker bind-mount infrastructure fact... writes directly into the HOST's services/backend
directory") — confirmed still true this session (Edit-tool changes to host files were immediately
visible inside the running container without a rebuild, verified during RFC-003's implementation).
**This is a development-mode configuration, not a hardened production one**: the running container's
code is not immutable, isn't what was actually built into the image, and can be altered without a
new image build or deployment — appropriate for the fast-iteration workflow this whole project has
used, a real gap if this exact `docker-compose.yml` were used to run a production deployment as-is.

No CI/CD pipeline exists in the repository (`.github/workflows/` — confirmed empty/absent by direct
search). No automated test-on-push, build-on-push, or deploy-on-push exists today.

## Test coverage

1,716 tests collected across 134 test files in `services/backend/tests/` (counted live this
session, `pytest --collect-only`). Full suite run multiple times this session (Production
Integration, RFC-001, RFC-003, this certification): consistently 4 pre-existing failures
(`test_northwind_quality_block`, `test_northwind_executive_summary`,
`test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage` — all the same
`asyncio.get_event_loop()` issue in Northwind-specific test helpers, unrelated to business logic),
zero new failures introduced by any change this session made. No frontend test suite was inspected
this session (out of scope — no frontend code was touched by any mission this session).

## Performance

**Not measured this session.** No load testing, latency benchmarking, or throughput measurement was
performed by this certification or any prior mission this session. Individual full-package
generations (dashboard + memo + presentation, one domain) completed in the range of several seconds
to low tens of seconds during this session's interactive use (observed, not rigorously timed) — GPU
forecast calls (`transformer`/`forecasting` services) are the likely dominant cost given the
architecture, but this is inference from the docker-compose topology, not a measurement. **This is
reported honestly as an unverified area, not a passing grade by omission.**

## Logging and error handling

Pervasive, consistent `_safe_build_*` / try-except-log.warning pattern across every engine this
session read in full (`intelligence_layer`, `evidence_coverage`, `driver_engine`, `risk_engine`,
`recommendation_engine`, `business_plausibility`, `executive_business_reasoning`, `entity_
intelligence`, `executive_narrative`, `decision_intelligence`, `evidence_graph`, `outcome_modeling`,
`execution_intelligence` — all wrapped individually in `_build_canonical_analysis`, each failure
degrading that one field to `None`/`[]` rather than sinking the whole request). This is a genuinely
strong, consistently-applied resilience pattern, re-confirmed by reading orchestrator.py in full this
session (RFC-003's implementation work required reading the entire function). The one architectural
weakness this same pattern enables: broad `except Exception: pass`/`log.warning(...)` blocks can mask
the exact kind of silent, no-error-raised behavior change `ARCHITECTURE_CERTIFICATION.md`'s Defect 1
exhibits — a metric silently changing produces no exception and no warning log, because nothing
*failed*, it just computed a different, equally-valid-looking answer. Robust failure handling and
observable *behavior-change* detection are different properties; this platform has the former in
depth and does not have the latter for this class of issue.

## Summary

Strong: determinism (qualified), reproducibility (qualified), test coverage, error handling. Real,
disclosed gaps: no application-level healthchecks, dev-mode bind-mounted deployment as shipped, no
CI/CD, performance unmeasured, and the two live-confirmed defects from `ARCHITECTURE_CERTIFICATION.
md`. None of these are silently omitted; each is graded specifically in
`EXECUTIVE_PLATFORM_CERTIFICATION.md`.
