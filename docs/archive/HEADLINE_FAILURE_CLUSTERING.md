# Headline Failure Clustering

Groups the 7 non-YES verdicts from `HEADLINE_RANKING_AUDIT.md`'s Step 3 executive review into root-
cause categories, ranked by frequency. Every domain is assigned to exactly one primary category
based on the mechanical defeat trace in `HEADLINE_SCORE_BREAKDOWN.md`, not on impression.

## Category 1 — Categorical class-eligibility exclusion ("Ratio/operational metric undervalued")

**4 of 14 domains (29%), 4 of 7 non-YES cases (57%): Pipeline, Supply Chain, HR, Logistics**

`executive_metric_intelligence/headline.py`'s eligibility gate, when the default is already
BUSINESS-classed, only ever considers `{EXECUTIVE, BUSINESS}` replacement candidates — Operational
candidates are excluded by a hard categorical filter, not a low score. This is not the mission's
generic "ratio metric undervalued" (a scoring problem); it is stronger: **the candidate is never
scored against the winner at all.**

| Domain | Winner (wrong) | Excluded without ever being scored | Eligible pool size |
|---|---|---|---|
| Pipeline | Maintenance Cost | Pump Efficiency, Flow Rate, Leak Rate, Pipeline Utilization, Pipeline Loss | 2 (both Business) |
| Supply Chain | Carrying Cost | OTIF, Order Fill Rate, Stockout Rate, Backorder Rate | 1 (Business) |
| HR | Payroll Cost | Attrition Rate, Time To Hire, Cost Per Hire, Productivity Index | **0 — empty** |
| Logistics | Freight Spend | Route Efficiency, Carrier Performance Score, Transit Time, On-Time Rate | 1 (Business) |

HR is the most severe instance: the eligible set is completely empty, so Payroll Cost wins with
**zero contest** — not because it beat anything, but because nothing was ever allowed to compete.

## Category 2 — Evidence-availability bias ("Forecast ignored" — inverted)

**2 of 14 domains (14%), 2 of 7 non-YES cases (29%): Marketing, Chinook**

The mission's suggested category "Forecast ignored" doesn't quite fit what was found — forecast
evidence is not *ignored*, it is *overweighted relative to its own presence*. `forecast_relevance`
gives full credit (15/15) to any candidate that happens to already have a computed forecast, and
half credit (7.5/15) to one that's merely forecast-*eligible* but wasn't computed. Since
`intelligence_layer.figures` computes forecasts for only a handful of pre-selected metrics per
domain (never the full candidate universe — see `HEADLINE_SCORE_BREAKDOWN.md`'s sparse Forecast
Sev. column), this factor rewards "which metric the platform happened to already forecast," not
"which metric has the more severe/important forecast."

| Domain | Winner | Winner's forecast_relevance | Better KPI passed over | Its forecast_relevance |
|---|---|---|---|---|
| Marketing | Ad Spend | 15.0 (live forecast, growth = -40.0%) | Return On Ad Spend | 7.5 (eligible, never computed) |
| Chinook | Customer Count | 15.0 (live forecast) | Total | 7.5 (eligible, never computed) |

## Category 3 — Tie-breaking issue

**1 of 14 domains (7%), 1 of 7 non-YES cases (14%): Manufacturing**

Once the Sprint 2 fix widens eligibility to include Operational candidates, Manufacturing's 20
Operational candidates split into two near-total tie clusters — ten tied at `business_importance_
score = 2.40` (identical `statistical_significance` component, since none are calculated/derived
and none have any other evidence), nine tied at `2.24`. The winner, "Machine Availability," is
correct-looking but was decided by the direction-conflict guard (`_direction_conflicts`) filtering
out some of the tied candidates before the final alphabetical fallback — a role that guard was
built to prevent briefing contradictions, not to arbitrate ties. Swap which 1-2 metrics happen to
have trend data and a different, equally arbitrary member of the same 10-way tie wins.

## Non-defect cases (7 of 14, correctly YES)

Retail, LPG, CRM, Finance, Northwind, Superstore, SaaS. Of these, LPG is flagged in the audit as
"fragile" — it shares Category 2's mechanism (won via `forecast_relevance` availability, not
demonstrated importance) but happened to land on a reasonable KPI. It is not counted as a failure
here because the executive-review verdict was YES, but the same evidence-availability bias that
produced Marketing's and Chinook's wrong pick is present in its win too — worth flagging as latent
risk, not scored as a current failure.

## Frequency ranking

| Rank | Category | Domains | Share of non-YES cases |
|---|---|---|---|
| 1 | Categorical class-eligibility exclusion | Pipeline, Supply Chain, HR, Logistics | 57% |
| 2 | Evidence-availability bias (forecast) | Marketing, Chinook | 29% |
| 3 | Tie-breaking issue | Manufacturing | 14% |

No instance in this 14-domain corpus was attributable to: Structural KPI dominates (fixed by
Sprint 2), Business objective undervalued (objective evidence is structurally unresolved
everywhere, so it cannot be blamed for a *specific* domain's outcome — see
`HEADLINE_ROOT_CAUSE_REPORT.md`), Risk undervalued, Trend overweighted, Metric tier dominates
(distinct from Category 1 — tier plays no role once the categorical class filter has already
decided eligibility), or Confidence dominates.
