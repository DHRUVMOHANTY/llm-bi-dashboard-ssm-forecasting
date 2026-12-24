# Shadow Regression Report

## Did Shadow fix the 6 named domains?

| Domain | Fixed? | Evidence |
|---|---|---|
| Marketing | **No** | Headline unchanged (Ad Spend). Closest Operational challenger (Cost Per Click, score 17.4) trails the default (Ad Spend, score 51.0) by **33.6 points** — nowhere near the 15.0 margin. |
| Pipeline | **No** | Headline unchanged (Maintenance Cost). Closest Operational challenger (Pressure, 17.4) trails the default (Maintenance Cost, 50.76) by **33.36 points**. |
| Supply Chain | **No** | Headline unchanged (Carrying Cost). Closest Operational challenger (Inventory Days, 45.08) actually OUTSCORES the default (Carrying Cost, 38.04) by 7.04 — a genuine near-miss — but does not clear the required 15.0 margin. |
| HR | **No** | Headline unchanged (Payroll Cost). Closest Operational challenger (Employee Engagement Score, 17.4) trails the default (Payroll Cost, 50.04) by **32.64 points**. |
| Logistics | **Yes** | Freight Spend → Shipment Volume. Automated evaluator: Incorrect → Good; Money Bias 100 → 0. See `HEADLINE_DIFFERENCE_REPORT.md`. |
| Manufacturing | **Partially** | Machine Availability → Wip Inventory Turns. Automated evaluator: Weak → Excellent. Manual verdict was UNCERTAIN (not a confirmed defect) — this is a swap between two plausible candidates, not a clear correction. |

**2 of 6 fully/partially fixed (33%). 4 of 6 unchanged.**

## Why the other 4 didn't move — the "entrenchment" finding

The determining factor for whether ANY domain could even be fixed is not how much evidence
coverage improved overall, but whether the **already-winning default metric's own evidence ALSO
improved**, since the same Evidence Coverage Sprint that gave challengers new forecast/risk/
driver/recommendation data gave the incumbent the SAME upgrade — and the incumbent started from a
massive head start in every unfixed domain:

| Domain | Default's shadow score | Best challenger's shadow score | Gap |
|---|---|---|---|
| Marketing | Ad Spend: 51.0 (forecast+risk+driver+rec ALL present) | Cost Per Click: 17.4 (nothing but statistical) | -33.6 |
| Pipeline | Maintenance Cost: 50.76 (all 4 present) | Pressure: 17.4 (statistical only) | -33.36 |
| HR | Payroll Cost: 50.04 (all 4 present) | Employee Engagement Score: 17.4 (statistical only) | -32.64 |
| Supply Chain | Carrying Cost: 38.04 (forecast+driver+rec, no risk) | Inventory Days: 45.08 (forecast+risk+driver+rec) | +7.04 (near miss) |

In Marketing, Pipeline, and HR, the incumbent metric was ALREADY the one `driver_engine`/
`risk_engine`/`recommendation_engine` computed evidence for (it was already the lead/headline
metric before the Evidence Coverage Sprint even ran) — so widening coverage to more candidates
gave the challenger SOME evidence, but the incumbent kept its full head start. Supply Chain is the
one case where the challenger's evidence vector actually surpassed the incumbent's (Carrying Cost
lacks a risk; Inventory Days has one) — but even a genuine evidence-magnitude lead of 7 points
isn't enough to clear a deliberately conservative 15-point margin.

**This is the sprint's most important structural finding**: richer evidence coverage alone cannot
fix a defect where the wrong metric is already the most-evidenced one. The Evidence Coverage
Sprint's own selection (`_candidate_metrics`, ranked by `importance_score`) computes evidence for
the TOP-ranked candidates first — which, for a Business-class cost/spend metric with a high raw
statistical score, is disproportionately likely to include the very metric that's already wrong,
before it reaches the genuinely-better-but-lower-statistical-score ratio/efficiency candidates
further down the list.

## New failures?

**None.** Every domain that was "both correct" or "both wrong" before this sprint remains exactly
the same after (see `SHADOW_VS_PRODUCTION.md`'s full tally: 0 "Production correct, Shadow wrong"
cases). The 3 domains that changed all moved in the improving direction per the real evaluator
(none regressed from Good/Excellent to Weak/Incorrect). This was independently re-verified via the
full backend pytest suite (see `GO_NO_GO_DECISION.md`) — 0 new test failures beyond the same 4
pre-existing baseline Northwind/asyncio flakes this project has reported every prior phase.

## Regression summary

| Metric | Result |
|---|---|
| Domains fixed (of 6 named) | 2 (33%) |
| Domains newly broken | 0 |
| Domains unchanged, previously correct | 6 |
| Domains unchanged, previously wrong | 5 |
| Net Headline Accuracy change (14-domain corpus) | +14.3 points (28.6% → 42.9%, see `SHADOW_SCORE_ANALYSIS.md`) |
