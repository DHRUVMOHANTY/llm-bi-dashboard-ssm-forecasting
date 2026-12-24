# Sprint 2 — Before / After

"Before" = the Evaluator Validation Sprint's fresh-corpus split (26 dashboards regenerated during
Executive Quality Sprint 1 + that validation effort). "After" = this sprint's clean 14-canonical-
domain corpus, regenerated in one pass with all four Sprint 2 fixes active. Per Work Item 5, Legacy
is reported separately and never merged into either number below.

## Headline metric, per domain (the clearest single signal)

| Domain | Before | After |
|---|---|---|
| Manufacturing | Record Count Has Plateaued | **Machine Availability Has Plateaued** |
| Pipeline | Maintenance Cost Has Plateaued | Maintenance Cost Has Plateaued (unchanged — diagnosed, deferred; see `HEADLINE_RANKING_TRACE.md`) |
| Logistics | Freight Spend Has Plateaued | Freight Spend Has Plateaued (unchanged — same reason) |
| LPG | A Mixed Picture Across operations | Dispatch Volume Has Plateaued |
| HR | (quarantined / no headline) | Payroll Cost Has Plateaued |
| Finance | (quarantined / no headline) | Revenue Has Plateaued |
| Retail | (quarantined / no headline) | Revenue Has Plateaued |
| Marketing | (quarantined / no headline) | Ad Spend Has Plateaued |

## Benchmark — Fresh Corpus (14 canonical dashboards)

| Metric | Before (26-dashboard fresh split) | After (14 canonical, Sprint 2) | Target | Hit? |
|---|---|---|---|---|
| Headline Accuracy | 15.4% | **28.6%** | 40%+ | Improved substantially, short of target — see explanation below |
| Recommendation Validity | 36.5% | **85.7%** | 60%+ | **Exceeded** |
| Confidence Reliability | 96.2% | **100%** | maintain 96% | **Exceeded** |
| Objective Alignment | 46.0% | **50.4%** | increase | **Met** |
| Money Bias | 61.5% | 64.3% | decrease | Not met — see explanation below |
| Duplicate Narratives | 50.0% | 50.0% | decrease | Flat — see explanation below |
| Executive Readiness | 56.5% | **63.6%** | improve | **Met** |

## Benchmark — Legacy Corpus (92 dashboards, untouched, reported separately, never merged)

| Metric | Legacy |
|---|---|
| Headline Accuracy | 8.7% |
| Objective Alignment | 47.3% |
| Money Bias | 27.2% |
| Recommendation Validity | 41.1% |
| Duplicate Narratives | 43.5% |
| Forecast Quality | 63.0% |
| Confidence Reliability | 77.8% |
| Executive Readiness | 58.7% |

## Explaining the 3 metrics that didn't hit target — per the mission's own instruction

**Headline Accuracy (28.6%, target 40%+).** Breaking down all 14: 4 Good/Excellent, 3 Weak
(F020), 7 Incorrect (F002/F018 money bias). The 7 Incorrect are Manufacturing/Pipeline/Logistics/
HR/Marketing/SaaS/Superstore/Supply Chain's Business-classed cost/volume metric beating an
Operational-classed ratio — the exact, diagnosed-but-deferred residual gap from
`HEADLINE_RANKING_TRACE.md` (raising `PER_UNIT`/`RATIO_RAW`'s tier has a corpus-wide blast radius
this sprint's scope discipline explicitly avoided). Of the 3 Weak: Northwind's "Mixed Picture"
template is correctly metric-less by design (not a bug); CRM's "Customer Lifetime Value" and
Manufacturing's "Machine Availability" are both real, correct headline picks that simply aren't
among that specific dashboard's 4 rendered KPI tiles — a genuine, newly-discovered, but separately-
scoped defect (headline selection and KPI-tile selection are independent processes) flagged in
`HEADLINE_RANKING_TRACE.md`, not one of this sprint's 4 confirmed defects, not fixed here. Closing
this gap needs Sprint 3's metric_intelligence tier work, not a Sprint 2 change.

**Money Bias (64.3%, up from 61.5%, target: decrease).** Not a regression from anything built this
sprint — the SAME "measurement-accuracy" effect Executive Quality Sprint 1 and the Evaluator
Validation Sprint both already documented: `money_bias_detector` can only flag a real bias when the
headline text resolves against an actual KPI tile. Sprint 2's fixes make MORE headlines resolve
correctly (see `HEADLINE_RANKING_TRACE.md`'s Manufacturing win), which lets the detector correctly
see and flag the SAME pre-existing, diagnosed, deferred Business-vs-Operational ranking gap on the
7 domains above — a defect this sprint found and documented but did not fix (see above). Expected
to improve once that Sprint 3 item lands.

**Duplicate Narratives (50.0%, flat, target: decrease).** Traced to a specific, already-known
cause: Executive Quality Sprint 1's own duplicate-suppression fix (`decision_layer/engine.py`)
replaces a repeated block with a fixed placeholder sentence; when two different blocks both get
de-duplicated, their placeholders are similar enough to each other that `duplication_evaluator`
correctly flags a NEW near-duplicate pair (confirmed by the Evaluator Validation Sprint on 2 of the
prior 26 fresh dashboards, and still present in this corpus). Not one of Sprint 2's 4 confirmed
defects; not fixed here; recommended for whichever sprint next revisits `decision_layer/engine.py`.

## Phase 71 root cause attribution, before/after (fresh corpus)

Before (26 dashboards): top module `narrative_planner.select_archetype` at 51/76 in the full-corpus
run (67%). After (14 canonical, this sprint): top modules `connector_forecasting.engine` (64%),
`driver_engine.engine` (57%), `query_dashboard.builder._lead_with` (57%) — a different, smaller,
lower-severity mix, and no single module dominates at the same 60-70% rate the pre-Sprint-2 corpus
showed. 11 of 14 dashboards (79%) still show a cross-stage cascade, comparable to prior phases'
72-73% — cascades are a structural property of how failures propagate across build stages and
weren't a target of this sprint's 4 confirmed defects.

## Regression

Full backend pytest suite, run twice (after Work Items 1-4, and again after Work Item 5's
regeneration): same 4 pre-existing baseline Northwind failures every phase this project has ever
reported, 0 new. Targeted suites for every touched module
(`test_executive_metric_intelligence_67a.py`, `test_entity_surface_359.py`,
`test_legacy_reconcile_395.py`, `test_query_dashboard.py`, `test_dashboard_quality.py`,
`test_cross_dataset_30_6.py`, `test_root_cause_30_5.py`) pass, including 4 new/updated tests
pinning the intentional Work Item 1 behavior change.
