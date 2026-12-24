# Analytics Quality Sprint 1 — GO / NO-GO

## Verdict: **GO**

Every success criterion in the mission brief is met, live-verified, twice (before and after a
self-caught fix to this sprint's own new code — see `SPRINT1_REPORT.md`). Zero analytics
decision changed. The reported bug (Attrition Rate = 1154%, Retention Rate = 8869%,
Absenteeism = 447%) is fixed at its exact root cause and does not reproduce.

## Evidence

### 1. The bug is fixed and does not reproduce

`SEMANTIC_INTEGRITY_BENCHMARK.md`'s before/after table, plus a live cross-domain scan finding
**0 impossible percentages, 0 incorrect units, 0 formatting errors** across 50 KPI widgets in
all 14 canonical domains (superset of the mission's required HR/Finance/Marketing/
Manufacturing/Retail/Logistics/CRM/Sales set).

### 2. No analytics decision changed

`python -m ci.run_gates` (Phase A's own regression gate, unmodified — the same tool every
prior mission this project has used for this exact check) against `ci/baseline_benchmark.json`:

```
Domains evaluated: 14 (errored: 0)
Metrics:
  decisionLayerCoherencePct: 100.0
  evidenceOwnershipPct: 100.0
  qaVerdictPassRatePct: 97.7
  qaTraceabilityPassRatePct: 100.0
  businessPlausibilityAvg: 90.7
  moneyBiasPct: 64.3
  executiveReadinessPct: 65.7

All gates passed.
```

Run twice — once immediately after the `query_dashboard/builder.py` fix, once again after the
follow-up Margin % classifier fix — **identical numbers both times**, matching Phase A's own
baseline exactly on all 7 gated metrics. No ranking, forecast, decision-layer, evidence-
ownership, QA, business-plausibility, or money-bias number moved by so much as one metric.

### 3. No regression in the existing test suite

Full backend pytest suite, run twice (before and after the Margin % fix): same 4 pre-existing
Northwind/asyncio baseline failures (`RuntimeError: There is no current event loop in thread
'MainThread'`) every mission this project has reported as an accepted, unrelated baseline —
**0 new failures**, both times. Plus 21 new tests (`tests/test_semantic_registry.py`), all
passing; `tests/test_query_dashboard.py`'s pre-existing 27 tests, all still passing including
the assertion that margin's `format` stays `"percent"`.

### 4. Frontend compiles clean

`npx tsc --noEmit` shows zero errors in any file this sprint touched (`KPIWidget.tsx`,
`dashboard.ts`); the frontend dev server's own compile log shows no errors after either
change.

## What this sprint deliberately did not do (disclosed, not silently skipped)

- **`narrative_graph`'s own "Signals"-section KPI cards** (a separate, independent widget-
  construction path from `query_dashboard.builder._kpi_widget`) are not classified — fixing
  them would require modifying `narrative_graph/`, which is "Narrative generation," explicitly
  forbidden by this mission's strict rules. 11 of the 50 audited KPI widgets come from this
  source; they use a different value path (`f.unit`, not the buggy `fmt == "percent"`
  pattern) and are not known to share the symptom, but were not audited. Flagged as a
  candidate for a follow-up, narrowly-scoped mission if a future audit finds they do.
- **`decomposition mode`** for the Contribution "may exceed 100% ONLY if decomposition mode is
  active" carve-out (Step 4) is not gated on an actual decomposition-mode flag — the
  registry's carve-out is conservative (name-signaled unbounded metrics are never flagged),
  which is a superset of the decomposition-only case and never produces a false positive
  against it, but doesn't distinguish the two. Wiring an actual decomposition-mode flag would
  require reading Driver Engine state, which is forbidden.
- **Performance** of the new classification/validation calls added to every KPI widget build
  was not benchmarked — each call is a handful of dict lookups and one optional string-parse
  regex over an already-resolved KPI record; expected negligible, not measured.

## Recommendation

Ship as-is. The two items above are legitimate, narrow, disclosed follow-ups — neither blocks
this sprint's own success criteria, both are explicitly out of this mission's forbidden-file
boundary to close within this sprint.
