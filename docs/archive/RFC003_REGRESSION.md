# RFC-003 Regression Report

## Full backend pytest suite

Run after implementation (all 5 changed files + 6 new tests in place):

```
FAILED tests/test_dashboard_quality.py::test_northwind_quality_block
FAILED tests/test_executive_summary.py::test_northwind_executive_summary
FAILED tests/test_forecast_section.py::test_sql_pandas_parity_of_forecast_series
FAILED tests/test_forecast_section.py::test_northwind_forecast_coverage
```

The same 4 pre-existing `RuntimeError: There is no current event loop in thread 'MainThread'`
failures every phase of this project has reported as an accepted baseline (an `asyncio.
get_event_loop()` issue in Northwind-specific test helpers, unrelated to evidence generation or
promotion). **Zero new failures.** `tests/test_evidence_coverage.py`: 17/17 passing (11 pre-existing
+ 6 new for RFC-003).

## Executive QA — genuinely reachable this time, and genuinely unaffected, for a reason worth stating precisely

RFC-001's regression pass found QA "structurally unreachable" because `qa_engine` never calls
`decision_layer_block`. RFC-002 predicted that a swap-in changing `bundle.drivers`/`risks`/
`recommendations_v2` directly would make QA's `check_forecast_quality`/`check_consistency`
genuinely reachable, and said this "must be re-run, not assumed clean." It was re-run.

**Finding, more precise than the RFC-002 prediction**: `qa_engine.runner.run_full` does not go
through `studio_session._build_canonical_analysis` at all — it calls `build_semantic_intelligence`
and computes its own headline metric directly (`_headline_from_ranking(intel.ranking, bundle,
adapter=adapter)`, confirmed by reading `qa_engine/runner.py` — notably **without** an
`evidence_coverage=` argument, unlike the studio path). This is a separate, hand-rolled pipeline
replica, not a second caller of the code this RFC changed. Grepped `qa_engine/` for
`promote_evidence`/`evidence_coverage`/`_build_canonical_analysis`: zero real references (one
comment mentioning `_build_canonical_analysis` by name, explaining why QA doesn't also call
Business Plausibility — not a call). **QA is unaffected by RFC-003 because it never executes the
changed code path, not merely because its checks are structurally inapplicable** (RFC-001's
finding, which was about a different mechanism).

A live consequence of this same fact, found while verifying it: QA's own headline-metric selection
diverges from `ca.metric` on 2 of the 4 domains this RFC touches — `finance` gets `'Operating
Profit'` from QA's path versus `'Revenue Growth'` from the studio path; `manufacturing` gets `'Oee'`
versus `'Wip Inventory Turns'`. This is a pre-existing fact about QA's independent pipeline
invocation, not something RFC-003 created or could have fixed within its scope (QA modification was
explicitly forbidden by the mission brief) — noted here because it surfaced during verification and
should not be silently dropped, but it is out of scope for this RFC to address.

Live spot-check, `qa_engine.runner.run_full`, the 4 affected domains + 2 controls:

```
lpg           metric=Dispatch Volume        error=None   forecast_quality not-applicable
crm           metric=Customer Lifetime Value error=None  forecast_quality not-applicable
finance       metric=Operating Profit       error=None   driver/risk/consistency not-applicable
manufacturing metric=Oee                    error=None   forecast_quality not-applicable
retail        metric=Revenue                error=None   (all checks applicable, all pass)
saas          metric=Mrr                    error=None   (all checks applicable, all pass)
```

No errors on any domain. QA's per-check applicability pattern for lpg/crm/manufacturing is
unchanged from what RFC-001 measured (still gated inapplicable, for the reason above) — confirming,
empirically this time, that QA truly is unreachable from this specific change.

## Business Plausibility — genuinely reachable, genuinely exercised, confirmed healthy

Unlike QA, `business_plausibility.validate(ca.bundle, ...)` runs *inside*
`_build_canonical_analysis`, and the promotion call site was deliberately placed before it — so
Business Plausibility DOES consume the promoted bundle. Two of its rule modules
(`semantics.py`, `narrative_dedup.py`) read `bundle.recommendations_v2` directly. This was verified
live, not assumed:

```
lpg           confidence_score=90.0   issues=1
crm           confidence_score=90.0   issues=1
finance       confidence_score=80.0   issues=2
manufacturing confidence_score=90.0   issues=1
```

All 4 domains produce a `PlausibilityReport` with no exception, scores in the normal 80–90/100
range, 1–2 issues each — consistent with the range other canonical domains have shown throughout
this project (see `BENCHMARK_REPORT.md`, `RC1_RELEASE_REPORT.md`). No crash, no degenerate score
(0 or 100 flat), no unbounded issue count. A pre/post byte-identical comparison isn't meaningful
here — the input genuinely, correctly changed by design — so "runs cleanly and produces sane output"
is the right regression bar, not "produces the same output."

## Analytics Evaluation

`evaluate_headline`, `money_bias_score`, `evaluate_business_objectives` read `dash.headline` and
`dash.kpis` only (re-confirmed by grep, zero references to `decisionLayer`/drivers/risks/recs in any
of the three — same finding RFC-001 made). RFC-003 does not touch `ca.metric` or `plan_kpis`, so
these three scores are unaffected by construction, not merely expected to be — no live re-run was
needed to establish this, since the code-level guarantee is unconditional (no metric-value
dependency exists in the read path at all).

`analytics_evaluation.metric_selection_evaluator`'s **F012 (over-focus on one KPI)** DOES read
driver/risk/recommendation metric names, so it was recomputed directly from the same lists captured
for `PROMOTED_EVIDENCE_REPORT.md` (equivalent to running the real evaluator against the real
persisted schema, since it operates on exactly these lists):

| | Before (RFC-002 baseline) | After (RFC-003) |
|---|---|---|
| Domains where F012 evaluates (≥3 refs) | 9 (retail, marketing, pipeline, lpg, supply_chain, crm, hr, manufacturing, saas) | 10 (same 9, **+ finance**, which now has enough evidence to be evaluable at all) |
| Domains where F012 fires (>70% one metric) | 9/9 evaluated | 10/10 evaluated |
| Reason for firing | 6 domains: correct-metric concentration (pre-existing, unrelated to this RFC). 3 domains (lpg/crm/manufacturing): **wrong**-metric concentration | 10 domains: correct-metric concentration throughout — the 3 wrong-metric cases are gone, finance is newly evaluated and also correctly concentrated |

**F012's raw finding count goes up by one (finance becomes evaluable), not down** — exactly the
outcome `ITEM3_IMPACT_ANALYSIS.md` and `GO_NO_GO_ITEM3.md` predicted and explicitly warned not to
oversell. This is not a regression in the meaningful sense (every flag is now about the correct
metric, not a wrong one), but it is also not an improvement by this evaluator's own count-based
metric, and this report does not claim otherwise. `F007`/`F014` (`driver_evaluator`) and `F019`
(`duplication_evaluator`) are metric-agnostic (confirmed in `PIPELINE_CONSUMERS.md`) and unaffected
by which metric a driver names — not re-verified live here since the code-level guarantee already
established in RFC-002 is unconditional.

## Conclusion

Zero new regressions at every layer checked: unit tests, full backend suite, Executive QA
(unaffected — confirmed to be a genuinely separate code path, not merely inapplicable checks),
Business Plausibility (genuinely reachable, verified to run cleanly and produce sane output),
Analytics Evaluation's core 3 scorers (unaffected by construction), and F012 (affected as predicted,
documented rather than glossed over — a nominal +1 finding count that reflects newly-evaluable
evidence and corrected metric concentration, not a new defect).
