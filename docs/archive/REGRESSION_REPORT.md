# Regression Report

## Full backend pytest suite

Run three times across this sprint: once before touching dashboard generation, once after the
diagnostic revert/restore cycle used to root-cause the Shadow-vs-production divergence
(`PRODUCTION_VS_SHADOW.md`), and once as a final confirmation with the integration in its shipped
state. All three runs show the identical result:

```
FAILED tests/test_dashboard_quality.py::test_northwind_quality_block
FAILED tests/test_executive_summary.py::test_northwind_executive_summary
FAILED tests/test_forecast_section.py::test_sql_pandas_parity_of_forecast_series
FAILED tests/test_forecast_section.py::test_northwind_forecast_coverage
```

All 4 are the same pre-existing `RuntimeError: There is no current event loop in thread
'MainThread'` failures (a `asyncio.get_event_loop()` / no-running-loop issue in Northwind-specific
test helpers, unrelated to headline ranking) that every phase of this project has reported as an
accepted baseline. **Zero new failures, zero flips from pass to fail, in any of the three runs.**

The dedicated new/updated test file, `tests/test_executive_metric_intelligence_67a.py` (39 tests:
33 pre-existing + 1 updated + 5 new), and the two sibling suites this sprint's evidence channel
depends on (`test_evidence_coverage.py`, 12 tests; `test_shadow_ranking.py`, 9 tests) all pass in
every run.

## Dashboard-level regression (the real, honest measure)

Two full, real 14-domain pipeline regenerations (true pre-integration vs. true post-integration,
methodology in `PRODUCTION_INTEGRATION_REPORT.md` and full table in `BENCHMARK_REPORT.md`):

| | Result |
|---|---|
| Domains where headline quality (Excellent/Good/Weak/Incorrect) got WORSE | **0 / 14** |
| Domains where Money Bias got worse (moved toward biased) | **0 / 14** |
| Domains where Objective Alignment got worse | **0 / 14** (1 improved: Manufacturing 20→40; 4 unchanged where computable; 1 unchanged where already changed — Finance 50→50) |
| Domains where the headline metric changed at all | 2 / 14 (Finance, Manufacturing) |
| Domains where a changed metric was followed by a QUALITY regression | **0 / 2** |

Both metric changes are traced individually in `PRODUCTION_VS_SHADOW.md` and confirmed evidence-
justified (real score gaps clearing the 15.0-point margin), not arbitrary.

## Self-caught issues during this sprint (both fixed before anything shipped)

1. **A real regression in my own first implementation draft**, caught by the existing test suite
   (not by review): eagerly computing `score_business_importance` before the early-return in
   `hierarchy_preferred_headline`'s cross-class branch surfaced an unrelated, pre-existing bug in
   `business_plausibility.constraints._concept_aliases` on a path that previously never reached it.
   Fixed by restoring the original function's lazy evaluation order. Detail in
   `PRODUCTION_INTEGRATION_REPORT.md`.
2. **A measurement artifact in my own first evaluation script**, caught by a manual counterfactual
   check (temporarily reverting the code and regenerating for real), not by assumption: cloning a
   dashboard and injecting a synthetic KPI tile for a "before" comparison produces a false
   Good→Weak "regression" signal for Manufacturing that does not exist in real production — the
   domain was already Weak, under either metric name, for a separate, pre-existing reason. Detail
   in `PRODUCTION_VS_SHADOW.md`. This is the same class of methodology error the Shadow Ranking
   Validation sprint's own script made and fixed; it recurred here because a fresh script was
   written rather than reusing that one verbatim, and was caught the same way — by verifying
   against a real artifact before trusting the number.

## Conclusion

Zero regressions, at both the code level (pytest) and the product level (dashboard quality,
measured on real regenerated output, twice). Full detail on the one real measured gain and the two
root-caused deviations from Shadow's predicted numbers: `PRODUCTION_VS_SHADOW.md` and
`BENCHMARK_REPORT.md`.
