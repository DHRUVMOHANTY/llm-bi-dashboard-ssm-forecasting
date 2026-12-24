# Shadow Score Analysis

Step 5: measured with the SAME real evaluators every prior sprint's numbers come from
(`analytics_evaluation.headline_evaluator`, `money_bias_detector`, `business_objective_evaluator`)
— run directly against the real production `ParsedDashboard` and an in-memory-only shadow variant
(never persisted), 14 canonical domains.

## Headline Accuracy

| | Excellent | Good | Weak | Incorrect | Accuracy (Excellent+Good) |
|---|---|---|---|---|---|
| Production | 0 | 4 | 3 | 7 | **28.6%** (4/14) |
| Shadow | 1 | 5 | 2 | 6 | **42.9%** (6/14) |

**+14.3 points.** Production's 28.6% matches Sprint 2's own independently-measured 28.6% almost
exactly (Sprint 2's fresh-corpus figure was measured on a slightly different regeneration run) —
confirms this sprint's capture methodology is measuring the same real thing, not an artifact of a
different corpus.

## Money Bias

| | Biased (score ≥ 60) | Not biased | Money Bias % |
|---|---|---|---|
| Production | 9 | 5 | **64.3%** |
| Shadow | 8 | 6 | **57.1%** |

**-7.1 points** (a decrease is the improving direction for this metric). Driven entirely by
Logistics (Freight Spend, money-biased at 100 → Shipment Volume, not money-biased at all, 0).

## Objective Alignment

Computable on 5 of 14 domains (`business_objective_evaluator` returns `None` when a domain has no
authored/expected-concept list — an honest "not evaluable," not a 0):

| | Average (where computable, n=5) |
|---|---|
| Production | 51.0 |
| Shadow | 55.0 |

**+4.0 points.** Driven by Manufacturing (20 → 40) with Finance flat (50 → 50) — the other 3
computable domains (Marketing, HR, CRM) were unchanged headlines, hence unchanged scores.

## Recommendation Validity, Executive Readiness — not measured

Per Step 5's own "only if affected": this sprint's shadow ranker changes ONLY the headline metric
selection. It does not touch `recommendation_engine`, `decision_layer`, or any downstream
consumer of the headline for recommendation generation — the shadow experiment never regenerates
recommendations against the new headline (doing so would require actually wiring the shadow
pick into the live pipeline, which this sprint's hard constraint forbids). Recommendation
Validity and Executive Readiness are correctly left unmeasured rather than estimated.

## Net picture

All 3 metrics moved in the improving direction, all driven by the same 2 of 14 domain changes
(Logistics's Money-Bias fix; Manufacturing's Weak→Excellent driving both Headline Accuracy and
Objective Alignment; Finance contributed to Headline Accuracy's denominator with no quality
change). The magnitude is real but modest — this is 2 genuine fixes out of 14 domains and 6
originally-flagged defects, not a broad correction. See `SHADOW_REGRESSION_REPORT.md` for why the
other 4 flagged domains didn't move, and `GO_NO_GO_DECISION.md` for what this means for adoption.
