# RFC-002 — Provenance Matrix

All 14 canonical domains, live full-package regeneration (`create_session` + `apply_message("build
the full package on the key business story")` — the same production entry point every prior
mission in this project has used). For each domain: the canonical headline (`ca.metric`), and for
every evidence artifact type, its **Displayed** metric (what `decisionLayer` — read by dashboard,
memo, and presentation alike, per RFC-001 — actually renders) and its **Origin** metric (the metric
the generating engine anchored to, at the point `driver_engine`/`risk_engine`/`recommendation_engine`
ran). For driver/risk/recommendation cards, Displayed and Origin are always the same value —
`decision_layer_block` renders these cards straight from `bundle.drivers`/`risks`/
`recommendations_v2` with no intermediate transform (confirmed in RFC-001; this audit re-confirms
it empirically for all 14 domains, not just the one spot-checked before). Only `forecastOutlook` has
a real Displayed/Origin split, because RFC-001 gave it a `metric` override that the other three
never received.

Legend: **MATCH** = artifact's metric equals `ca.metric`. **MISMATCH** = artifact exists and names a
different metric. **N/A** = nothing was generated for this artifact (empty list — itself never a
defect; "no material driver/risk/recommendation" is each engine's documented, valid answer).

## Forecast (registry.lead_forecast_metric — the Origin for every other artifact type)

| Domain | ca.metric (Headline) | Origin (lead_forecast_metric) | Forecast candidate pool | Match? |
|---|---|---|---|---|
| retail | Revenue | Revenue | Record Count, Revenue | MATCH |
| marketing | Ad Spend | Ad Spend | Ad Spend, Record Count | MATCH |
| pipeline | Maintenance Cost | Maintenance Cost | Maintenance Cost, Record Count | MATCH |
| lpg | Dispatch Volume | **Record Count** | Record Count | **MISMATCH** |
| supply_chain | Carrying Cost | Carrying Cost | Carrying Cost, Record Count | MATCH |
| crm | Customer Lifetime Value | **Record Count** | Record Count | **MISMATCH** |
| finance | Revenue Growth | **Revenue** | Record Count, Revenue | **MISMATCH** |
| hr | Payroll Cost | Payroll Cost | Payroll Cost, Record Count | MATCH |
| northwind | Revenue | Revenue | Order Count, Product Count, Record Count, Revenue | MATCH |
| chinook | Customer Count | Customer Count | Customer Count, Record Count | MATCH |
| superstore | Sales | Sales | Record Count, Sales | MATCH |
| manufacturing | Wip Inventory Turns | **Record Count** | Record Count | **MISMATCH** |
| logistics | Freight Spend | Freight Spend | Freight Spend, Record Count | MATCH |
| saas | Mrr | Mrr | Mrr, Record Count | MATCH |

**10/14 MATCH (71.4%).** Every one of the 4 mismatches shares the same signature: the candidate pool
either contains only `Record Count` (LPG, CRM, Manufacturing — the pool collapsed to a single item)
or never contains the true headline at all because it is a derived/computed metric, not a directly
forecastable raw measure (Finance's `Revenue Growth`).

## Driver cards

| Domain | ca.metric | Displayed = Origin | # drivers | Match? |
|---|---|---|---|---|
| retail | Revenue | Revenue | 5 | MATCH |
| marketing | Ad Spend | Ad Spend | 4 | MATCH |
| pipeline | Maintenance Cost | Maintenance Cost | 5 | MATCH |
| lpg | Dispatch Volume | **Record Count** | 4 | **MISMATCH** |
| supply_chain | Carrying Cost | Carrying Cost | 3 | MATCH |
| crm | Customer Lifetime Value | **Record Count** | 4 | **MISMATCH** |
| finance | Revenue Growth | — | 0 | N/A (no drivers generated) |
| hr | Payroll Cost | Payroll Cost | 4 | MATCH |
| northwind | Revenue | — | 0 | N/A |
| chinook | Customer Count | — | 0 | N/A |
| superstore | Sales | — | 0 | N/A |
| manufacturing | Wip Inventory Turns | **Record Count** | 4 | **MISMATCH** |
| logistics | Freight Spend | — | 0 | N/A |
| saas | Mrr | Mrr | 5 | MATCH |

**6/9 evaluable MATCH (66.7%).** 5 domains are N/A (no drivers at all for that dataset — a
materiality-gate outcome, not this audit's concern).

## Risk cards

| Domain | ca.metric | Displayed = Origin | # risks | Match? |
|---|---|---|---|---|
| retail | Revenue | Revenue | 2 | MATCH |
| marketing | Ad Spend | Ad Spend | 1 | MATCH |
| pipeline | Maintenance Cost | Maintenance Cost | 2 | MATCH |
| lpg | Dispatch Volume | **Record Count** | 1 | **MISMATCH** |
| supply_chain | Carrying Cost | — | 0 | N/A |
| crm | Customer Lifetime Value | **Record Count** | 1 | **MISMATCH** |
| finance | Revenue Growth | — | 0 | N/A |
| hr | Payroll Cost | Payroll Cost | 2 | MATCH |
| northwind | Revenue | — | 0 | N/A |
| chinook | Customer Count | — | 0 | N/A |
| superstore | Sales | Sales | 1 | MATCH |
| manufacturing | Wip Inventory Turns | **Record Count** | 1 | **MISMATCH** |
| logistics | Freight Spend | — | 0 | N/A |
| saas | Mrr | Mrr | 3 | MATCH |

**6/9 evaluable MATCH (66.7%).**

## Recommendation cards

| Domain | ca.metric | Displayed = Origin | # recs | Match? |
|---|---|---|---|---|
| retail | Revenue | Revenue | 2 | MATCH |
| marketing | Ad Spend | Ad Spend | 2 | MATCH |
| pipeline | Maintenance Cost | Maintenance Cost | 2 | MATCH |
| lpg | Dispatch Volume | **Record Count** | 2 | **MISMATCH** |
| supply_chain | Carrying Cost | Carrying Cost | 1 | MATCH |
| crm | Customer Lifetime Value | **Record Count** | 2 | **MISMATCH** |
| finance | Revenue Growth | **Revenue** | 1 | **MISMATCH** |
| hr | Payroll Cost | Payroll Cost | 2 | MATCH |
| northwind | Revenue | — | 0 | N/A |
| chinook | Customer Count | Customer Count | 1 | MATCH |
| superstore | Sales | — | 0 | N/A |
| manufacturing | Wip Inventory Turns | **Record Count** | 2 | **MISMATCH** |
| logistics | Freight Spend | Freight Spend | 1 | MATCH |
| saas | Mrr | Mrr | 2 | MATCH |

**8/12 evaluable MATCH (66.7%).**

## Forecast Outlook (post-RFC-001 — the one artifact with a real Displayed ≠ Origin split)

| Domain | ca.metric | Displayed (decisionLayer.forecastOutlook.metric) | Origin (lead_forecast_metric) | Match? |
|---|---|---|---|---|
| retail | Revenue | Revenue | Revenue | MATCH |
| marketing | Ad Spend | Ad Spend | Ad Spend | MATCH |
| pipeline | Maintenance Cost | Maintenance Cost | Maintenance Cost | MATCH |
| lpg | Dispatch Volume | **N/A** (honest abstention) | Record Count | N/A — not MISMATCH |
| supply_chain | Carrying Cost | Carrying Cost | Carrying Cost | MATCH |
| crm | Customer Lifetime Value | **N/A** | Record Count | N/A |
| finance | Revenue Growth | **N/A** | Revenue | N/A |
| hr | Payroll Cost | Payroll Cost | Payroll Cost | MATCH |
| northwind | Revenue | Revenue | Revenue | MATCH |
| chinook | Customer Count | Customer Count | Customer Count | MATCH |
| superstore | Sales | **N/A** | Sales | N/A (no forecast_growth for Sales itself) |
| manufacturing | Wip Inventory Turns | **N/A** | Record Count | N/A |
| logistics | Freight Spend | Freight Spend | Freight Spend | MATCH |
| saas | Mrr | Mrr | Mrr | MATCH |

**8/8 evaluable MATCH (100%)** — this is exactly RFC-001's already-reported result, reproduced here
as part of the same live pass for a single self-consistent dataset.

## Example worked in full (Manufacturing) — the illustration the mission brief sketched, verified

```
ca.metric:                         Wip Inventory Turns
lead_forecast_metric (Origin):     Record Count
forecast candidate pool:           [Record Count]      ← single-item, no alternative existed

Driver cards   — Displayed=Origin: Record Count  (4 cards)   MISMATCH
Risk cards     — Displayed=Origin: Record Count  (1 card)    MISMATCH
Rec cards      — Displayed=Origin: Record Count  (2 cards)   MISMATCH
Forecast Outlook — Displayed:      N/A (honest abstention, RFC-001)
                    Origin:        Record Count
```

Note: the brief's own illustrative example showed the Driver Card's *Displayed* value as "Wip
Inventory Turns" (i.e. already matching the headline). Live data shows this is not the case — driver
cards still display "Record Count," unchanged since before RFC-001, because RFC-001 deliberately
never touched card generation (see `DECISION_LAYER_COHERENCE.md`'s "what did NOT change" section).
The brief's example was illustrative, not a claim about current system state; this matrix reports
what was actually measured.
