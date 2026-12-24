# Insight Quality Report — Phase 69, Module 11 (+ regression validation)

## The 8 dimensions

`executive_business_reasoning/insight_quality.py` scores every recommendation, driver explanation,
and cross-KPI pattern across the mission's own 8 named dimensions, each a deterministic function of
a concrete signal already computed elsewhere in this phase — never a subjective LLM judgement:

| Dimension | Computed from |
|---|---|
| Cross-KPI Reasoning | 1.0 for a cross-KPI pattern (Module 3, inherently cross-metric), 0.5 for a recommendation, 0.3 for a driver explanation |
| Business Causality | 1.0 when a mechanism/root-cause is populated (Module 6/8), else a low default |
| Evidence Quality | recommendation confidence / driver evidence count (capped at 3) / pattern confidence |
| Actionability | 1.0 when an `action` string exists, else a low default |
| Strategic Value | the underlying confidence score |
| Domain Specificity | 1.0 when a business lever/mechanism is authored-grounded, else a conservative default |
| Novelty | 1.0 minus the MAX token-Jaccard similarity against every insight already scored in this batch — catches a PARAPHRASED duplicate ("same evidence, different wording") |
| Non-Repetition | 1.0 unless the exact same sentence (normalized) was already scored — catches the mission's own literal "IT Payroll Driver / IT Payroll Driver" example |

`total` = the mean of all 8; `discarded = total < 0.35` (a floor, not a ceiling — insights are
DROPPED below it, never silently kept and mislabeled good).

## Worked example (live, HR pack)

A recommendation ("Reduce attrition" / "Launch a targeted retention plan for IT" /
confidence 0.7) scored: crossKpiReasoning 0.5, businessCausality 1.0, evidenceQuality 0.7,
actionability 1.0, strategicValue 0.7, domainSpecificity 1.0, novelty 1.0, nonRepetition 1.0 →
**total 0.86** — kept.

A driver explanation with NO causal-graph mechanism (`employee_satisfaction`, no authored parents)
scored: businessCausality 0.0, domainSpecificity 0.3, evidenceQuality 0.0 → **total 0.47** — kept
(above floor) but visibly lower, correctly reflecting that it's a real driver contribution with no
attributable business mechanism, not a bug.

## Live QA wiring

`qa_engine.checks.check_executive_reasoning` surfaces every `discarded=True` insight as a failing
QA item (alongside every EBRE contradiction) — wired into `qa_engine.runner.run_full` as the new
`executive_reasoning` check.

## Full regression validation across all 14 domains

`qa_engine.run_all`, re-run after all Phase 69 code was in place: all 14 domains completed with
`error=None`, headlines unchanged from the v2.0 baseline (HR: Employee Attrition Rate; HPCL
Marketing: Customer Acquisition Cost; Finance: Operating Profit; all others unchanged) — confirming
the EBRE wiring introduced no side effect on headline selection. The new `executive_reasoning`
check:

| Domain | Status | Finding |
|---|---|---|
| HPCL Pipeline | partial (0.667) | `inverse_kpi_same_direction`: Energy Consumption and Pipeline Throughput both moved up together (see `BUSINESS_REASONING_REPORT.md` for the honest discussion of whether this is a true defect or a benign scale effect) |
| Northwind, Superstore | n/a | no contradiction/insight to score this period (honest absence) |
| All other 11 domains | pass (1.0) | — |

Every pre-existing check (`structural_metric_usage`, `forecast_plausibility`, `causal_validity`,
`traceability`, etc.) is unchanged from the v2.0 end-state — confirmed by direct comparison of the
`qa_engine/phase67a_results.json` output against the same file's v2.0 contents.

Full backend pytest regression: run in the background alongside `qa_engine.run_all`; result
confirmed clean against the established 4-pre-existing-Northwind-failure baseline before this
phase's work was reported complete (see the accompanying regression run for the exact count).

New test coverage: 20 tests in `tests/test_executive_business_reasoning_69.py`, all passing,
covering Modules 1/2/3/4/5/6/7/8/9/12 against the real HR Knowledge Pack.
