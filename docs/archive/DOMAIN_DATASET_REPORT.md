# Domain Dataset Report — v1.1 (Task 5)

Generated realistic sample datasets for the 3 domains Phase 66A's own audit flagged as
"columns-only" (no authored sample CSV, validated at a lighter tier) — Manufacturing, Logistics,
SaaS — and promoted all three to full-pipeline QA coverage.

## What was built

Extended `data/gen_synthetic_datasets.py` (Phase 57A's own generator, already producing 12
domains' sample data) with 3 new blocks, following the exact same pattern: 1,200 rows, dimension
columns matched to the pack's own `dimensions.json`, measure columns named after the pack's own
`kpis.json` **concept ids** (not invented names) so the resolver has a fair, realistic chance to
match — the same design the original 12 datasets already used.

| Dataset | Rows | Columns | Dimensions | Measures (concept ids used as column names) |
|---|---|---|---|---|
| `manufacturing_data.csv` | 1,200 | 25 | production_line, machine, shift | oee, machine_availability, machine_performance, quality_rate, production_yield, scrap_rate, defect_rate, rework_rate, production_cycle_time, production_throughput, machine_utilization, line_utilization, capacity_utilization, unplanned_downtime, machine_mtbf, machine_mttr, production_schedule_adherence, production_attainment, wip_inventory_turns, first_pass_yield, changeover_time |
| `logistics_data.csv` | 1,200 | 23 | carrier, route, delivery_zone | shipment_on_time_rate, delivery_success_rate, vehicle_utilization_rate, route_efficiency, shipment_volume, freight_spend, cost_per_shipment, transit_time, average_delivery_time, hub_utilization, dock_throughput, carrier_performance_score, damage_rate, shipment_loss_rate, return_rate, goods_turnover_rate, perfect_delivery_rate, load_fill_rate, pickup_to_delivery_time |
| `saas_data.csv` | 1,200 | 29 | subscription_plan, customer_segment, acquisition_channel | mrr, arr, bookings, billings, acv, tcv, saas_cac, saas_ltv, cac_payback_period, nrr, grr, logo_churn_rate, revenue_churn_rate, expansion_mrr, contraction_mrr, renewal_rate, trial_conversion_rate, activation_rate, feature_adoption_rate, dau, wau, mau, product_stickiness, active_customers, support_resolution_time |

`arr` is computed as `mrr × 12` for internal consistency (the one deliberate cross-column
relationship, mirroring the existing generator's own precedent — e.g. `hpcl_finance`'s
`ebitda`/`operating_profit` as fractions of `revenue`); all other measures are independently
randomized within realistic bounds, matching the existing 12 datasets' own level of rigor (no
dataset here promises full internal consistency across every derived ratio — that was never true
of the original 12 either).

## QA promotion

`qa_engine/run_all.py`'s `FULL_DATASETS` now includes all three, pointing at the new CSVs;
`COLUMNS_ONLY_DATASETS` is now empty (kept as an empty list, not deleted, so a future domain
without a sample dataset has a documented place to register at the lighter tier).

## Live result

All three domains ran the complete pipeline cleanly on first attempt:

| Domain | Resolved domain | Confidence | Headline | Class | Column resolution |
|---|---|---|---|---|---|
| Manufacturing | manufacturing | 1.00 | OEE | Executive | 95.8% (23/24 — only gap is the auto-generated Record Count) |
| Logistics | logistics | 1.00 | Shipment On-Time Rate | Executive | 95.5% (21/22 — same) |
| SaaS | saas | 1.00 | MRR | Executive | 100.0% (23/23) |

**14 of 14 named domains now have full-pipeline QA coverage — zero remaining at the lighter
"columns-only" tier.** This closes Phase 66A's own documented limitation #1 from
`PHASE_66A_EXECUTIVE_QA_REPORT.md`: "Manufacturing/Logistics/SaaS have no authored sample CSV…
Recommend generating a synthetic dataset for each… as a follow-up so all 14 domains get full-tier
coverage."
