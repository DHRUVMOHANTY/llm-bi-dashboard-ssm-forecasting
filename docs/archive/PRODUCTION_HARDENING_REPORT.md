# Production Hardening Report

Maps every gap `PRODUCTION_READINESS.md` (Executive Platform Certification) identified to what this
mission did about it. Analytics-neutral throughout — see `PHASEA_IMPLEMENTATION.md` for why each
change qualifies as operational, and `PHASEA_REGRESSION_REPORT.md` for the live proof nothing analytical
moved.

## Gap-by-gap

| `PRODUCTION_READINESS.md` finding | Status after Phase A | Detail |
|---|---|---|
| `EKL_NARRATIVE_ADAPTER` process-global contamination, unsafe by construction | **Fixed** | `narrative_adapter_enabled()` context manager, applied at both real mutation sites. Live-reproduced the exact failure mode pre-fix, live-confirmed it's gone post-fix. |
| No application-level health checks (backend/frontend/transformer/forecasting) | **Fixed** | All 4 now have `healthcheck:` blocks in both compose files, using each service's own existing `/health` route. |
| Dev-mode bind-mounted deployment shipped as the only configuration | **Fixed** | `docker-compose.prod.yml` — built images, no bind mounts, production start commands. Dev file untouched. |
| No CI/CD pipeline | **Fixed (with a disclosed scope limit)** | `.github/workflows/ci.yml` — pytest + a live regression gate against QA/Plausibility/Analytics Evaluation. Not verified against a real GitHub Actions run (`CI_CONFIGURATION.md`); GPU-dependent forecast paths are out of scope for standard runners (documented, not silently skipped). |
| Benchmark numbers not comparable across missions (verbosity undocumented) | **Tooling delivered, not yet retrofitted** | `benchmark_provenance.py` gives every *future* benchmark a way to record this; this session's own past benchmarks (including this session's `FINAL_BENCHMARK.md`) are not retroactively re-stamped — that would mean editing analytics-adjacent capture scripts this mission's strict rules put out of scope. |
| HR's missing Executive Summary | **Not in scope for this mission** | A dashboard-rendering-layer gap; this mission was explicitly forbidden from touching dashboard rendering. Remains open, tracked in `REGRESSION_HISTORY.md`. |
| Repair Priority Items 2 (`select_forecast_measures` candidate pool) and 4 (`plan_kpis`) | **Not in scope for this mission** | Both are analytics/evidence-generation changes, explicitly forbidden by this mission's strict rules. Unchanged, still open, still correctly tracked from `RENDERING_COHERENCE_AUDIT.md` onward. |
| Performance not measured | **Still not measured** | Genuinely out of this mission's scope (no load-testing task was assigned); still an open, disclosed gap. |

## What "safer" means concretely after this mission

- A process that runs Executive QA or `knowledge_audit` tooling no longer silently changes
  behavior for whatever runs in that process afterward — verified by direct causal reproduction,
  not just code review.
- An orchestrator (Docker Swarm, Kubernetes, or Compose's own `--wait` flag) can now detect a
  hung-but-running `backend`, `frontend`, `transformer`, or `forecasting` container, not just a
  crashed one.
- A production deployment of this platform, if one is stood up from `docker-compose.prod.yml`, runs
  the exact code that was built and reviewed — not whatever happens to be on the host filesystem at
  container-start time.
- A regression in Executive QA pass rate, Business Plausibility, decisionLayer coherence, evidence
  ownership, or Money Bias is now caught automatically on every push/PR, not only when someone
  happens to run a certification mission by hand.

## What is explicitly still open

Everything in the "Not in scope" / "Still not measured" rows above, plus: no automated deploy step
(CI validates, it does not deploy — `DEPLOYMENT_GUIDE.md`), no secrets manager beyond `.env`, no
multi-host orchestration. None of these were asked for by this mission's five tasks; none are
silently claimed as done.
