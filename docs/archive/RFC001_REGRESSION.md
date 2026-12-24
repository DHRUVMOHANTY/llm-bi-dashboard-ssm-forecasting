# RFC-001 Regression Report

## Full backend pytest suite

Run twice: once immediately before implementation (baseline), once after all 5 files were changed
and the 6 new tests were added. Both runs show the identical result:

```
FAILED tests/test_dashboard_quality.py::test_northwind_quality_block
FAILED tests/test_executive_summary.py::test_northwind_executive_summary
FAILED tests/test_forecast_section.py::test_sql_pandas_parity_of_forecast_series
FAILED tests/test_forecast_section.py::test_northwind_forecast_coverage
```

The same 4 pre-existing `RuntimeError: There is no current event loop in thread 'MainThread'`
failures every phase of this project has reported as an accepted baseline (unrelated to headline/
decision-layer logic — an `asyncio.get_event_loop()` issue in Northwind-specific test helpers).
**Zero new failures.**

`tests/test_decision_layer.py`: 16/16 passing (10 pre-existing + 6 new for RFC-001).

## Executive QA

`qa_engine.runner.run_full` (unmodified — this RFC does not touch `qa_engine`) does not call
`decision_layer_block` or `build_decision_layer` at all (confirmed by grep: zero references in
`qa_engine/`). Run live against 3 real datasets post-implementation as a structural confirmation,
not because a code path connects them:

```
HPCL Retail     metric=Revenue                    error=None  bi_score=83.75
HPCL Marketing  metric=Customer Acquisition Cost   error=None  bi_score=65.79
HPCL Pipeline   metric=Pipeline Throughput         error=None  bi_score=50.92
```

No errors, no changed values in kind — QA is structurally and empirically unaffected.

## Business Plausibility

`business_plausibility` was not touched and does not consume `decision_layer_block`/
`build_decision_layer` (confirmed by grep, zero references). It runs earlier in the pipeline
(`_build_canonical_analysis`, before decisionLayer is ever assembled) and cannot be affected by a
change to a downstream schema-assembly function.

## Analytics Evaluation

`analytics_evaluation`'s three scoring evaluators (`evaluate_headline`, `money_bias_score`,
`evaluate_business_objectives`) read `dash.headline` and `dash.kpis` only — never `decisionLayer`
(confirmed by reading `headline_evaluator.py`, `money_bias_detector.py`,
`business_objective_evaluator.py`; zero references to `decisionLayer` in any of the three). Verified
live, re-scoring the real regenerated Manufacturing and Finance dashboards against the exact
baseline numbers `BENCHMARK_REPORT.md` established:

| Domain | Headline Quality | Money Bias | Objective Alignment |
|---|---|---|---|
| Manufacturing (before RFC-001, `BENCHMARK_REPORT.md`) | Weak | 0.0 | 40.0 |
| Manufacturing (after RFC-001, re-measured) | Weak | 0.0 | 40.0 |
| Finance (before RFC-001, `BENCHMARK_REPORT.md`) | Good | 60.0 | 50.0 |
| Finance (after RFC-001, re-measured) | Good | 60.0 | 50.0 |

**Byte-identical.** Full 14-domain benchmark re-verification: `RFC001_BENCHMARK.md`.

## Dashboard-level regression (all 14 domains, real full-package regeneration)

No domain's headline text, KPI tiles, primary chart, or Analytics Evaluation score changed —
RFC-001 touches exactly one field (`decisionLayer.forecastOutlook.metric`) and nothing upstream or
alongside it. The only observed changes are the 4 domains documented in
`DECISION_LAYER_COHERENCE.md`, each moving from a false statement (MISMATCH) to an honest omission
(N/A) — never the reverse, never a new mismatch introduced anywhere.

## Conclusion

Zero regressions at every layer checked: unit tests, full backend suite, Executive QA, Business
Plausibility (structurally unreachable from this change), Analytics Evaluation (empirically
re-verified byte-identical), and live dashboard/memo/presentation content for all 14 domains.
