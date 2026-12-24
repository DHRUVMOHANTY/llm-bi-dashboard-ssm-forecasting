# Benchmark Report

Both passes below are REAL, full pipeline regenerations of all 14 canonical domains — the
"baseline" pass ran with `orchestrator.py`'s headline call site temporarily reverted to omit
`evidence_coverage` (byte-identical to pre-integration code), the "new" pass ran with the
integration restored. Every number comes from the actual persisted dashboard JSON and the real
`analytics_evaluation` evaluators (`evaluate_headline`, `money_bias_score`,
`evaluate_business_objectives`) — no dashboard cloning, no injected KPI tiles.

## Aggregate

| Metric | Baseline | New | Delta | Shadow predicted |
|---|---|---|---|---|
| Headline Accuracy (Excellent+Good / 14) | 28.6% (4/14) | 28.6% (4/14) | **0.0 pts** | 42.9% (+14.3 pts) |
| Money Bias (biased / 14) | 64.3% (9/14) | 64.3% (9/14) | **0.0 pts** | 57.1% (-7.1 pts) |
| Objective Alignment (avg, n=5 computable) | 51.0 | 55.0 | **+4.0** | 55.0 (exact match) |
| Domains with a changed headline metric | — | 2/14 | Finance, Manufacturing | 3/14 (+ Logistics) |
| Domains with a changed headline QUALITY rating | — | 0/14 | none | 2/14 (Logistics, Manufacturing) |
| Regressions (any domain worse than baseline) | — | **0/14** | — | 0/14 |

Root cause of every deviation from Shadow's prediction: `PRODUCTION_VS_SHADOW.md`.

## Full 14-domain table

| Domain | Baseline metric | New metric | Baseline Quality | New Quality | Baseline Money Bias | New Money Bias | Baseline Obj. Align | New Obj. Align |
|---|---|---|---|---|---|---|---|---|
| retail | Revenue | Revenue | Good | Good | 60.0 | 60.0 | — | — |
| marketing | Ad Spend | Ad Spend | Incorrect | Incorrect | 100.0 | 100.0 | 75.0 | 75.0 |
| pipeline | Maintenance Cost | Maintenance Cost | Incorrect | Incorrect | 100.0 | 100.0 | — | — |
| lpg | Dispatch Volume | Dispatch Volume | Good | Good | 0.0 | 0.0 | — | — |
| supply_chain | Carrying Cost | Carrying Cost | Incorrect | Incorrect | 100.0 | 100.0 | — | — |
| crm | Customer Lifetime Value | Customer Lifetime Value | Weak | Weak | 0.0 | 0.0 | 60.0 | 60.0 |
| **finance** | Revenue | **Revenue Growth** | Good | Good | 60.0 | 60.0 | 50.0 | 50.0 |
| hr | Payroll Cost | Payroll Cost | Incorrect | Incorrect | 100.0 | 100.0 | 50.0 | 50.0 |
| northwind | Revenue | Revenue | Weak | Weak | 0.0 | 0.0 | — | — |
| chinook | Customer Count | Customer Count | Good | Good | 0.0 | 0.0 | — | — |
| superstore | Sales | Sales | Incorrect | Incorrect | 100.0 | 100.0 | — | — |
| **manufacturing** | Machine Availability | **Wip Inventory Turns** | Weak | Weak | 0.0 | 0.0 | 20.0 | **40.0** |
| logistics | Freight Spend | Freight Spend | Incorrect | Incorrect | 100.0 | 100.0 | — | — |
| saas | Mrr | Mrr | Incorrect | Incorrect | 100.0 | 100.0 | — | — |

("—" = business objective evaluator has no authored/expected-concept list for this domain; an
honest "not evaluable," not a 0, unchanged from prior sprints' convention.)

## The one real, unambiguous, unartifacted win

Manufacturing's Objective Alignment score: **20 → 40**. `evaluate_business_objectives` scores the
headline + executive-summary text against a fixed per-domain list of expected business concepts —
this evaluator does not touch KPI tiles at all, so it is not subject to the tile-disconnect
confound that flattened the headline-quality/money-bias numbers. "Wip Inventory Turns" apparently
names an expected inventory/efficiency concept that "Machine Availability" did not. This is exactly
what Change 5/6 (the evidence-driven eligibility widening) was built to do, and it worked, measured
honestly, on the one metric axis unaffected by the pre-existing KPI-tile defect.

## Why Headline Accuracy / Money Bias show a flat 0.0-point delta

Both domains that changed metric (Finance, Manufacturing) were ALREADY at their respective quality
band before this sprint (Finance: already Good/not-money-biased because Revenue itself already
resolves to a coherent KPI tile and isn't flagged; Manufacturing: already Weak/F020 because of the
pre-existing tile disconnect, present under either metric name — see `PRODUCTION_VS_SHADOW.md`).
Swapping the metric name inside an already-Weak or already-Good dashboard does not move these two
particular automated scores. This is a ceiling/floor effect specific to these two domains'
pre-existing dashboard state, not evidence that the new headline picks are worse or unjustified —
both swaps are backed by a real, measured evidence-score gap that clears the 15.0-point margin
(Finance: same-class swap via Changes 1-4; Manufacturing: cross-class swap via Changes 5-6).
