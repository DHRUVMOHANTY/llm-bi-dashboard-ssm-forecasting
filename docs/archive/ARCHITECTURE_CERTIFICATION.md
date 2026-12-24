# Architecture Certification

Read-only review. Confirms — or refutes, where evidence disagreed — five architectural properties
this multi-session project has claimed throughout: single source of truth, pipeline ownership,
consumer ownership, metric propagation, rendering consistency. Two genuine defects were found and
are reported in full below, not summarized away.

## Single source of truth — CONFIRMED, with one newly-discovered exception

`studio_session/canonical_analysis.py::CanonicalExecutiveAnalysis`, built exactly once per request
by `_build_canonical_analysis` and threaded read-only into every surface builder — re-read this
session (RFC-001, RFC-003) and confirmed still true: `bundle`, `plan`, `forecasts`, `ranking`,
`evidence_coverage`, `metric`, `plausibility`, `reasoning`, `root_cause`, `narrative_authority`,
`decision_package`, `evidence_graph`, `outcome_model`, `execution_plan` are all computed once and
shared. Cross-surface consistency (dashboard/memo/presentation share byte-identical `decisionLayer`
content) was verified live for all 14 domains as recently as this certification.

**The exception, newly discovered this session**: `qa_engine.runner.run_full` does NOT go through
`_build_canonical_analysis` — it calls `intelligence_layer.build_semantic_intelligence` and its own
copy of `_headline_from_ranking` directly (confirmed in `RFC003_REGRESSION.md`). This is a second,
independent, hand-rolled pipeline replica, not a consumer of the one canonical source of truth. It
was built this way deliberately (QA needs to run against a dataset without a full studio session),
but it means QA's own headline-metric selection can diverge from what a real user session would
produce for the same dataset — confirmed live: Finance and Manufacturing pick different metrics
under QA's path than under the studio path. This does not violate "one canonical analysis per
request" (QA's request is a genuinely different, offline kind of request) but it does mean QA is
validating a SIMULATION of the platform's reasoning, not the platform's actual reasoning path,
for the two fields (`metric`, adapter enablement) it computes independently.

## Pipeline ownership — CONFIRMED for decision evidence; TWO NEW DEFECTS FOUND affecting reproducibility

Evidence ownership (who computes drivers/risks/recommendations/forecasts, and for which metric) is
now cleanly owned end-to-end: `intelligence_layer.build_semantic_intelligence` → `evidence_coverage.
build_evidence_coverage` (wide sweep) → `evidence_coverage.promote_evidence` (RFC-003, narrows to
`ca.metric`) → `bundle.drivers`/`risks`/`recommendations_v2` → `decision_layer.decision_layer_block`
→ every surface. Verified live, today, 100% coherent across all 14 domains (`FINAL_BENCHMARK.md`).

Two genuinely new defects surfaced by this certification's own methodology (neither was found by
any prior mission this session, because no prior mission's capture scripts happened to trigger
them):

### Defect 1 — `EKL_NARRATIVE_ADAPTER` is a process-global mutable flag with no scoping, and two call
sites mutate it with no cleanup

`enterprise_knowledge/context/narrative_adapter.py`'s enablement gate reads
`os.environ.get("EKL_NARRATIVE_ADAPTER", "")` — off unless explicitly truthy.
`studio_session/orchestrator.py::_build_session_adapter` calls `narrative_adapter_for(...)` with NO
`force_enabled` override, so it depends entirely on this global flag.
`qa_engine/runner.py::run_full` (and `run_columns_only`) and `knowledge_audit/fallback_check.py`
(at **module import time**) all set `os.environ["EKL_NARRATIVE_ADAPTER"] = "true"` **unconditionally
and permanently** — no `try/finally`, no context manager, no restoration of the prior value.

**Live-confirmed causal reproduction**: generating Marketing's dashboard in a fresh process gives
`ca.metric = "Ad Spend"`. Setting `os.environ["EKL_NARRATIVE_ADAPTER"] = "true"` mid-process (exactly
what `qa_engine.runner.run_full` does as a side effect) and regenerating the SAME dashboard in the
SAME process gives `ca.metric = "Customer Acquisition Cost"` — a different headline, different
drivers, different risks, different recommendations, all silently, with no error and no log
signal. This was discovered because this certification's first draft capture script interleaved
generation and QA calls per domain in one loop — every domain generated *after* the first QA call
picked a systematically different metric than the same domain generates in isolation. Once
diagnosed, the capture was split into two isolated processes (`FINAL_BENCHMARK.md`'s stated
methodology) and the contamination disappeared entirely, confirming the mechanism precisely.

**Blast radius, assessed honestly**: `qa_engine` and `knowledge_audit` are NOT imported anywhere
under `api/` (confirmed by grep) — the live FastAPI server process, under today's deployment
topology, never imports either module, so this contamination cannot currently reach real user
traffic. This is a real, verified mitigating fact, not a guess. But the underlying mechanism is
unsafe by construction: the moment anyone runs QA or `knowledge_audit` tooling in a process that
also serves — or will later serve — live generation requests (a shared admin REPL, a notebook, a
future `/api/admin/qa` endpoint someone adds because it's a natural, tempting thing to wire up,
or simply invoking QA as a startup smoke-test before the server begins serving traffic), every
subsequent request in that process silently gets different reasoning, until the process restarts.

**A correct, precedented fix pattern already exists in this codebase**, unused by the two offending
call sites: `enterprise_knowledge/evaluation/benchmark.py::_ekl_enabled` is a
`@contextmanager` that saves the prior value, sets the flag, and restores it in a `finally` block
for a *different* flag (`EKL_INTEGRATION`). Applying the identical pattern to
`EKL_NARRATIVE_ADAPTER` in `qa_engine/runner.py` and `knowledge_audit/fallback_check.py` is a small,
low-risk, already-proven fix — not a redesign.

### Defect 2 — the studio session's `PACKAGE` action hardcodes `verbosity="detailed"` and silently
overrides any caller-supplied value

`WorkingPlan.verbosity` defaults to `"medium"`. Presetting `session.working_plan.verbosity =
"medium"` before calling `apply_message(session, "build the full package...")` does not stick — the
PACKAGE action classifier resolves the "full package" prompt and forces `detailed` regardless,
confirmed live. This is very likely intentional design ("full package" reasonably implies "give me
everything"), not a bug — but it means every capture script this session used the "build the full
package" prompt (Mission B's spot-checks, RFC-002, RFC-003, this certification) measured `detailed`
verbosity, while `Production Integration`'s original `BENCHMARK_REPORT.md` measured `medium`
verbosity (via a different, more direct generation path). Full impact: `FINAL_BENCHMARK.md` and
`REGRESSION_HISTORY.md`. This is reported as an architecture/methodology finding, not a defect to
fix — but it is a real, previously-undocumented source of number-for-number non-comparability across
this whole session's reports that a reader deserves to know about explicitly.

## Consumer ownership — CONFIRMED

`PIPELINE_CONSUMERS.md` (RFC-002)'s producer→consumer map was spot-checked again this session
(RFC-003's regression pass) and found still accurate: `qa_engine`'s metric-alignment-sensitive
checks gate inapplicable rather than fail on a metric mismatch; `analytics_evaluation`'s core 3
scorers never read `decisionLayer`; F012 does. No new consumer was found this session beyond what
RFC-002 already mapped, other than the QA-pipeline-independence finding above (a producer-side
finding, not a new consumer).

## Metric propagation — CONFIRMED for evidence generation; TWO KNOWN, DOCUMENTED, UN-REMEDIATED GAPS remain

`ca.metric` now propagates correctly into `forecastOutlook` (RFC-001), `drivers`/`risks`/
`recommendations_v2` (RFC-003) — 100% coherent, live-confirmed today. It does NOT yet propagate into:
- `registry.lead_forecast_metric` itself (the ≤4-item forecast candidate pool `select_forecast_
  measures` seeds) — Repair Priority Item 2, unchanged, still causes `lead_forecast_metric` to
  mismatch `ca.metric` on 4/14 domains (unaffected by RFC-003, since `promote_evidence` deliberately
  never touches this field).
- `plan_kpis` (the KPI tile row) — Repair Priority Item 4, unchanged. Manufacturing's KPI tile list
  was confirmed empty again in this certification's own data, same as `RFC003_BENCHMARK.md` reported.

Both are pre-existing, already-documented, already-scoped-for-a-future-mission gaps — not new
findings, and correctly out of scope for every RFC that has run this session (each was explicitly
forbidden from touching Widget Planner / KPI Planner).

## Rendering consistency — CONFIRMED

Dashboard/memo/presentation `decisionLayer` blocks: byte-identical across all 14 domains, verified
live as part of this certification's own capture (same mechanism established in RFC-001, reconfirmed
in RFC-003, reconfirmed again here — three independent live measurements now agree).

## Summary

Architecture grade: see `EXECUTIVE_PLATFORM_CERTIFICATION.md`. The core "one canonical analysis,
shared by everything" design holds up under renewed scrutiny and is the platform's strongest
architectural property. The two new findings (env-var contamination, PACKAGE verbosity override) are
real, live-confirmed, and neither was known before this certification — both are being reported here
for the first time, with an honest assessment of blast radius (Defect 1: not reachable from live
traffic today, but unsafe by construction; Defect 2: a methodology transparency issue, not a bug).
