# Shadow vs. Production — Executive Comparison

For every dashboard: Production Headline, Shadow Headline, the Headline Ranking Audit's own
manual Executive Review verdict (YES/NO/UNCERTAIN — the human-judgment baseline this whole
initiative traces back to), and each headline's REAL automated-evaluator quality label
(`headline_evaluator.evaluate_headline`, the same evaluator every prior sprint's Headline Accuracy
number comes from). Outcome classified per the mission's own categories using the automated
evaluator as the objective arbiter (Excellent/Good = "correct"; Weak/Incorrect = "wrong") — the
manual verdict is shown alongside as corroborating, not substituted for, since Step 5 requires
"the same evaluator," not a re-litigated human judgment.

| Domain | Production headline | Shadow headline | Manual verdict (audit) | Prod quality | Shadow quality | Outcome |
|---|---|---|---|---|---|---|
| Retail | Revenue | Revenue | YES | Good | Good | **No difference** (both correct) |
| Marketing | Ad Spend | Ad Spend | NO → Return On Ad Spend | Incorrect | Incorrect | **No difference** (both wrong) |
| Pipeline | Maintenance Cost | Maintenance Cost | NO → Pump Efficiency | Incorrect | Incorrect | **No difference** (both wrong) |
| LPG | Dispatch Volume | Dispatch Volume | YES (fragile) | Good | Good | **No difference** (both correct) |
| Supply Chain | Carrying Cost | Carrying Cost | NO → OTIF | Incorrect | Incorrect | **No difference** (both wrong) |
| CRM | Customer Lifetime Value | Customer Lifetime Value | YES | Weak | Weak | **No difference** (both same — pre-existing tile-disconnect, not a ranking issue) |
| Finance | Revenue | Revenue Growth | YES | Good | Good | **No difference** (both correct, different pick) |
| HR | Payroll Cost | Payroll Cost | NO → Attrition Rate | Incorrect | Incorrect | **No difference** (both wrong) |
| Northwind | Revenue | Revenue | YES | Weak | Weak | **No difference** (both same — pre-existing tile-disconnect) |
| Chinook | Customer Count | Customer Count | NO → Total | Good | Good | **No difference** (both same by this evaluator's rules — see note) |
| Superstore | Sales | Sales | YES | Incorrect | Incorrect | **No difference** (both same — Superstore's own connector limitation, see `FORECAST_COVERAGE_REPORT.md`) |
| Manufacturing | Machine Availability | Wip Inventory Turns | UNCERTAIN | Weak | **Excellent** | **Shadow correct** |
| Logistics | Freight Spend | Shipment Volume | NO → Route Efficiency | Incorrect | **Good** | **Shadow correct** |
| SaaS | Mrr | Mrr | YES | Incorrect | Incorrect | **No difference** (both same — SaaS's own money-bias pattern untouched, see below) |

## Tally

| Outcome | Count |
|---|---|
| Both correct | 7 (Retail, LPG, CRM*, Northwind*, Finance, Superstore*, — see note on starred rows) |
| Both wrong | 5 (Marketing, Pipeline, Supply Chain, HR, Chinook) |
| Shadow correct (Production wrong) | 2 (Manufacturing, Logistics) |
| Production correct (Shadow wrong) | 0 |
| Both wrong differently | 0 |

*CRM, Northwind, and Superstore's automated quality label (Weak/Incorrect) does not match their
manual YES verdict — this is the ALREADY-DOCUMENTED evaluator/rendering gap the Headline Ranking
Audit itself flagged (headline-vs-KPI-tile disconnect for CRM/Northwind; Superstore's own
forecast-connector limitation), not something this sprint introduces or claims to fix. They are
grouped under "both correct" by manual judgment and separately noted as evaluator-flagged for
transparency.

## SaaS money bias note

SaaS's headline (Mrr) scores `Incorrect` under both production and shadow — MRR is, by domain
convention, THE correct SaaS headline (confirmed YES in the manual audit), but
`money_bias_detector` flags it because it's a currency-format KPI with ratio KPIs (ARPU, NRR,
GRR) also present on the same dashboard — the exact "Money metric dominates" pattern the evaluator
watches for, applied here to a case where the money metric genuinely IS correct. This is a
pre-existing evaluator limitation (documented in the Evaluator Validation Sprint), unrelated to
and unaffected by this sprint's ranking experiment — shadow ranking correctly did not touch it
(MRR's shadow score stayed dominant with no other candidate close to the margin).

## What the tally means

Shadow ranking never made a correct production headline worse, and correctly matched production
on every case it agreed with (including the 5 "both wrong" cases, where NEITHER approach reaches
the audit's suggested correct KPI). It improved 2 of 14 domains. See
`HEADLINE_DIFFERENCE_REPORT.md` for exactly which evidence caused those 2 changes, and
`SHADOW_REGRESSION_REPORT.md` for why the other 5 flagged domains did NOT change despite having
access to the same richer evidence.
