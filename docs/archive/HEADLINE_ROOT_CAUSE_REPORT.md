# Headline Root Cause Report

Step 6 (correlation / feature importance / failure heatmap) plus a synthesis of the full audit.
N=14 (one observation per canonical domain) — small enough that a Pearson correlation coefficient
is not a reliable primary tool here; both a coefficient view and a mechanism-count view (more
trustworthy at this sample size) are reported, and they agree.

## Correlation matrix (n=14, informational only)

| Signal (winner − runner-up delta) | Correlation with "production winner == naive rank-1 reconstruction" |
|---|---|
| `metric_class_order` delta | 0.14 |
| `business_importance_score` delta | 0.41 |
| `importance_score` (statistical) delta | 0.23 |

These coefficients are **not trustworthy as a primary finding** and are reported only for
completeness: the outcome variable is 1 for 14/14 domains (the reconstruction matches production
everywhere it was independently verified — see `HEADLINE_RANKING_AUDIT.md`'s methodology note), so
there is essentially no variance to correlate against. A correlation computed against a near-
constant target is numerically unstable and should not be read as "business importance is the most
important factor" — the mechanism-count view below is the trustworthy version of this same
question.

## Feature importance — by decisive-factor mechanism count (trustworthy version)

For each domain, the REAL production decision (winner vs. best rival in the actual eligible set,
not the generic reconstruction) was traced to exactly one decisive mechanism:

| Decisive mechanism | Domains | Count |
|---|---|---|
| `business_importance_score` gap (same-class comparison) | Retail, Marketing, Pipeline, LPG, Supply Chain, Finance, Chinook, Superstore, Logistics, SaaS | 10 |
| Categorical class gate (no rival was ever eligible) | CRM, HR, Northwind | 3 |
| Direction-conflict guard arbitrating a statistical tie | Manufacturing | 1 |

Read together with `HEADLINE_FAILURE_CLUSTERING.md`, the important nuance is that "business
importance score gap" being the most *frequent* decisive mechanism does **not** mean it is the most
important thing to fix — in 8 of those 10 cases the score gap correctly separates a clearly bigger
metric from a clearly smaller one (Revenue vs Marketing Spend, MRR vs ARR), and the audit's
Step 3 review scored those as YES. The 2 cases where this same mechanism produced a wrong answer
(Marketing, Chinook) share a specific, narrow cause (Result 2 below), not a general weighting
problem. The categorical class gate, despite deciding only 3/14 outcomes directly, is responsible
for 4/7 of the actual defects (Category 1 in the clustering report) because it also silently
governs which candidates are even allowed to reach the score-gap comparison in Pipeline, Supply
Chain, and Logistics — the class gate is upstream of the score-gap mechanism in those domains, so
its true blast radius is larger than its "decisive mechanism" count alone shows.

## Failure heatmap

| Domain | Categorical exclusion | Evidence-availability bias | Tie-break fragility | Verdict |
|---|---|---|---|---|
| Retail | — | — | — | YES |
| Marketing | — | ● | — | NO |
| Pipeline | ● | — | (would apply if fixed) | NO |
| LPG | (present, floor already widened) | ● | ● (10-way tie) | YES (fragile) |
| Supply Chain | ● | — | (would apply if fixed) | NO |
| CRM | (present, floor already widened) | — | ● (11-way tie, doesn't change winner) | YES |
| Finance | — | — | — | YES |
| HR | ● (empty eligible set) | — | — | NO |
| Northwind | — (already Executive) | — | — | YES |
| Chinook | — | ● | — | NO |
| Superstore | — | — | — | YES |
| Manufacturing | (present, floor already widened) | — | ● (10-way tie, decides winner) | UNCERTAIN |
| Logistics | ● | — | (would apply if fixed) | NO |
| SaaS | — | — | — | YES |

`●` = this mechanism actively produced the domain's defect. Parenthetical = the mechanism is
present/latent but did not change the current outcome (either because the domain doesn't have a
BUSINESS default that excludes Operational, or because the tie happened to resolve acceptably).

## Root cause synthesis

Three independent, evidenced root causes, not one:

1. **The eligibility gate is categorical, not scored** (`executive_metric_intelligence/
   headline.py`'s `PROTECTED` branch: `eligible = {EXECUTIVE, BUSINESS}` only when default is
   BUSINESS). This is the single highest-leverage defect — it is the direct or indirect cause of
   4/7 defects (Pipeline, Supply Chain, HR, Logistics) and would also govern LPG/CRM/Manufacturing
   if their defaults were ever BUSINESS-classed instead of Structural. Confirmed structurally
   immune to weight tuning (`RANKING_SENSITIVITY_ANALYSIS.md`, Result 2).
2. **`forecast_relevance` rewards evidence *availability*, not evidence *magnitude* or
   *importance*** — `intelligence_layer.figures` computes a forecast for only a small,
   pre-selected subset of a domain's candidates (1-4 of 10-21, confirmed in
   `HEADLINE_SCORE_BREAKDOWN.md`'s sparse Forecast Sev. column), so whichever candidate happens to
   be in that subset gets a structural scoring advantage unrelated to its true importance. Root
   cause of Marketing and Chinook's defects, and a latent risk in LPG's currently-acceptable win.
3. **Tie-density in the Operational tier** — `metric_intelligence`'s role/tier table assigns the
   same `(tier, base_score)` to every unauthored `PER_UNIT`/`RATIO_RAW` measure regardless of
   whether it's a genuine KPI (Pump Efficiency, OEE) or a minor attribute (Discount, Anomaly Flag)
   — the same gap Sprint 2 and the v2.0 phase both already diagnosed and deferred. This produces
   the 9-to-20-way exact ties visible throughout `HEADLINE_SCORE_BREAKDOWN.md`, which the direction-
   conflict guard then arbitrates as an unintended side effect (Manufacturing).

A fourth, environment-level factor compounds all three: the EKL Narrative Adapter is off by
default in this deployment, so `ekl_priority` (25 pts) and `business_criticality` (15 pts) — 40 of
the Business Importance Score's 100 points, and the entirety of "Business Objective" resolution —
are always zero/unresolved. This is not itself a code defect, but it means the current ranking
operates on well under half its designed evidence surface, which directly explains why so many
candidates land in exact numeric ties: with EKL evidence present, most of today's ties would very
likely resolve on `ekl_priority` alone before ever reaching the weaker factors.

See `MINIMUM_FIX_RECOMMENDATIONS.md` for the smallest evidenced next step.
