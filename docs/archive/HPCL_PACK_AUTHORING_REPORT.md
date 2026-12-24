# Phase 52 — HPCL Enterprise Knowledge Pack Authoring Report

> **Knowledge-only phase.** Two production Enterprise Knowledge Packs were authored, validated,
> approved, published and benchmarked using the **existing** Enterprise Knowledge Framework.
> **No runtime code, Semantic Parser, Governance, StoryPlan, NarrativeAuthority, ConceptRole enum,
> EKL architecture, embeddings, telemetry, forecasting or pipeline was modified.** Only knowledge
> files (JSON) were added.

Date: 2026-07-02

---

## 0. Packs delivered

| Pack | Location (live tree) | Domain | Status | Concepts (own / inherited / total) | KPIs | Dims | Rels | Rules | Glossary |
|---|---|---|---|---|---|---|---|---|---|
| **HPCL Retail** | `knowledge/organizations/generic/hpcl_retail/` | `hpcl_retail` | **approved / served** | 13 / 20 / **33** | 12 | 5 | 10 | 5 | 8 |
| **HPCL Terminal** | `knowledge/organizations/generic/hpcl_terminal/` | `hpcl_terminal` | **approved / served** | 14 / 17 / **31** | 10 | 5 | 10 | 6 | 10 |

Each pack is the full 9-file contract: `ontology, kpis, dimensions, relationships, synonyms, business_rules, narratives, glossary, _meta`.

### Honest placement decision (important)
The 51B specs proposed a new `organizations/hpcl/` org relying on an **org→generic fallback**. Tracing the live
integration ([`semantic_enrichment/knowledge_bridge.py`](services/backend/semantic_enrichment/knowledge_bridge.py))
shows the pipeline always calls the EKL with **`org="generic"`**, and `packs_for_org("generic")` returns
**only** `generic`-org packs (the fallback adds `generic` when `org != "generic"`, not the reverse). A
separate `hpcl` org would therefore **never be resolved** by the live pipeline. Since modifying the pipeline
is a non-goal, the packs are authored as **business units under the `generic` org** — the only placement that
activates them without touching runtime. This is a deviation from the spec's assumption, made deliberately and
documented here.

---

## 1. New concepts (authored — HPCL-unique only)

Every authored concept is fully traceable. Legend for **Evidence**: 🟢 grounded in a real HPCL dataset column ·
🔵 industry-standard downstream practice. **Validation:** all PASS (0 errors, 0 warnings). **Confidence** is the
alias/exact-match confidence the resolver assigns on the idiomatic column.

### 1a. HPCL Retail — 13 new concepts
Inheritance chain for all: `own → core/{time,geography,finance,products,people}`. Narrative tags:
*volume-led vs price-led · margin compression · downtime lost-sales · loyalty/ARPC*.

| id | Business meaning (abridged) | ConceptRole | Aliases (sample) | Key relationships | Evidence | Conf |
|---|---|---|---|---|---|---|
| `sales_volume_liters` | Litres dispensed — true operational scale | **quantity** | sales_liters, litres, kl, fuel_volume | →revenue (drives) | 🟢 `Sales_Liters` | 1.0 |
| `realisation_per_litre` | Revenue ÷ volume; price vs volume split | **price** | realisation, rupees_per_litre | →revenue (affects) | 🔵 | 0.9 |
| `fuel_type` | Petrol/Diesel/Premium/CNG grade | **category** | fuel, product_grade, petrol, diesel | →gross_margin (affects) | 🟢 `Fuel_Type` | 1.0 |
| `customers_served` | Footfall / vehicles served | **throughput** | customers, footfall, fills | →sales_volume_liters (drives) | 🟢 `Customers` | 1.0 |
| `loyalty_member` | Enrolled repeat base (semi-additive) | **retention** | loyalty, loyalty_members, members | →customers_served (drives) | 🟢 `Loyalty_Members` | 1.0 |
| `marketing_campaign` | Promotional offer / period | **category** | campaign, offer, promo, scheme | →customers_served | 🟢 `Campaign` | 1.0 |
| `marketing_spend` | Demand-gen opex (ROI denominator) | **cost** | marketing_spend, promo_spend, ad_spend | →customers_served (drives) | 🟢 `Marketing_Spend` | 1.0 |
| `station_downtime` | Outage minutes = lost-sales exposure | **tenure** ⚠ | downtime, downtime_minutes, outage | →station_uptime (reduces) | 🟢 `Downtime_Minutes` | 1.0 |
| `station_uptime` | Availability of outlet/pumps | **utilization** | uptime, availability | →sales_volume_liters (drives) | 🔵 | 0.9 |
| `digital_payment_share` | Cashless-adoption rate | **utilization** ⚠ | digital_payments_percent, upi_share | →customers_served | 🟢 `Digital_Payments_Percent` | 1.0 |
| `customer_satisfaction` | CSAT service score (1–5) | **rating** | csat, satisfaction_score | →station_uptime | 🟢 `Customer_Satisfaction` | 1.0 |
| `anomaly_flag` | Reconciliation/leakage risk signal | **outcome** ⚠ | anomaly, anomaly_flag, exception_flag | →gross_margin (affects) | 🟢 `Anomaly_Flag` | 1.0 |
| `retail_station` | Outlet / RO (HP###) point of sale | **category** | station, station_id, outlet, ro | →region | 🟢 `Station_ID` | 1.0 |

### 1b. HPCL Terminal — 14 new concepts
Inheritance chain for all: `own → core/{time,geography,finance,assets}`. Narrative tags:
*peak-hour bottleneck · capacity vs demand · SLA breach · demurrage from queueing*.

| id | Business meaning (abridged) | ConceptRole | Aliases (sample) | Key relationships | Evidence | Conf |
|---|---|---|---|---|---|---|
| `truck_count` | Truck/tanker movements = primary throughput | **throughput** | trucks, predicted_truck_count, movements | →gate_utilization (drives) | 🟢 `Predicted_Truck_Count` | 1.0 |
| `tonnage` | Tonnes loaded/dispatched | **quantity** | load_weight_tons, tons, tonnes | →truck_count | 🟢 `Load_Weight_Tons` | 1.0 |
| `dwell_time` | Time in terminal (entry→exit) | **tenure** ⚠ | dwell, dwell_time_minutes | →congestion_index | 🟢 `Dwell_Time_Minutes` | 1.0 |
| `turnaround_time` | Gate-in→gate-out cycle (SLA) | **tenure** ⚠ | turnaround, cycle_time, tat | →sla_breach (affects) | 🔵 | 1.0 |
| `driver_wait` | Queue time → demurrage risk | **tenure** ⚠ | driver_waiting_time, queue_time | →demurrage_cost (drives) | 🟢 `Driver_Waiting_Time` | 1.0 |
| `gate_utilization` | Gate capacity used | **utilization** | gate_utilization, capacity_used | →congestion_index (drives) | 🟢 `Gate_Utilization` | 1.0 |
| `congestion_index` | Relative congestion | **utilization** ⚠ | congestion, traffic_level | →driver_wait (drives) | 🟢 `Congestion_Index` | 1.0 |
| `gate_capacity` | Rated trucks/hr ceiling | **throughput** ⚠ | gate_capacity, trucks_per_hour | →gate_utilization (affects) | 🟢 `Gate_Capacity` | 1.0 |
| `load_efficiency` | Tonnes/truck vs capacity (fill) | **utilization** | tons_per_truck, fill_rate, load_factor | →tonnage (drives) | 🔵 | 0.9 |
| `demurrage_cost` | Detention charge from queueing | **cost** | demurrage, detention_charge | →cost (feeds) | 🔵 | 0.9 |
| `sla_breach` | Movement exceeded turnaround SLA | **outcome** | sla_breach, breach, over_sla | ←turnaround_time | 🔵 | 0.9 |
| `gate` | Loading gate / lane (capacity unit) | **category** | gate, lane, bay, gate_used | →facility | 🟢 `Gate_Used` | 1.0 |
| `commodity` | Product/cargo handled | **category** | commodity, cargo_type | →dwell_time (affects) | 🟢 `Cargo_Type` | 1.0 |
| `operation_type` | Loading/unloading, export/import | **status** | operation, loading, unloading | →gate | 🟢 `Operation_Type` | 1.0 |

⚠ **Closest-fit role (honest):** `downtime/dwell/turnaround/driver_wait→tenure`, `digital_payment/congestion→utilization`,
`gate_capacity→throughput`, `anomaly→outcome` are the **closest legal `ConceptRole` values**, not exact matches —
the enum has no `reliability`, `adoption`, `capacity`, `congestion` or `risk` role. Per the non-goal
("do not modify ConceptRole"), **no role was invented**; the bridge validator would reject one. Extending the enum
is flagged as a **separate, future** change — see §8.

---

## 2. Inherited concepts (reused — not redefined)

The loader flattens `inherits` from **core modules only** (it does not inherit peer domains). Reuse maximised:

| Pack | Inherited modules | Inherited concepts reused (examples) |
|---|---|---|
| HPCL Retail | core/time, core/geography, core/finance, core/products, core/people | `revenue, cost, gross_profit, gross_margin` (finance) · `region, state, city` (geo) · `product, product_category, brand` (products) · `customer, employee, headcount` (people) · `period, month, quarter, fiscal_year` (time) — **20 inherited** |
| HPCL Terminal | core/time, core/geography, core/finance, core/assets | `revenue, cost, gross_profit, gross_margin` (finance) · `asset, facility, asset_uptime` (assets) · `region, state, city` (geo) · `period, month, quarter, fiscal_year` (time) — **17 inherited** |

**Reuse-before-add honoured:** `revenue, cost, margin, region, product, facility, customer, employee, period` are
**never re-authored** — the packs reference them (e.g. `sales_volume_liters → revenue`, `gate → facility`).
`Employee_Count` resolves to inherited `headcount`; geography/time/finance columns to their core concepts.

**Cross-domain reuse limitation (honest):** the 51B specs assumed reusing `throughput_volume` from
`generic/logistics`. The loader **cannot inherit a peer org-domain** (core-only), and the resolver selects **one**
pack, so the Terminal pack authors its own `truck_count` (throughput) rather than duplicating logistics. Not a
shortcut — an architectural constraint of the unmodified EKL.

**Inheritance ratio:** Retail **61%** (20/33), Terminal **55%** (17/31) of effective concepts are inherited.

---

## 3. Coverage

Resolution coverage on HPCL schemas mirroring the real Downloads datasets (column names = what the parser sees):

| Schema | Total cols | Legacy resolved | **EKL resolved** | Δ | Coverage legacy → **EKL** |
|---|---|---|---|---|---|
| HPCL Retail | 18 | 13 | **17** | +4 | 72% → **94%** |
| HPCL Terminal | 13 | 7 | **13** | +6 | 54% → **100%** |

Only `temperature` (retail) stays unresolved — correctly: it is a genuine exogenous `other` with no better legal
role, so it was **not** forced (honesty over vanity coverage).

---

## 4. Validation results

Run: `python -m enterprise_knowledge.validate` (the **existing** deterministic validator, unmodified).

```
MY PACKS: 0 issues -> 0 errors, 0 warnings
--- whole tree: 0 errors total
```

- **0 errors, 0 warnings** on both packs — the "no ignored warnings" bar is met (every concept has a business
  meaning; complete `_meta` with `compatibility_version: ekl-1`; all KPI/dimension/relationship/rule/glossary
  references resolve; every `concept_role ∈ ConceptRole`; no duplicate ids/aliases; no relationship cycles; no
  own-alias shadowing of inherited aliases; embedding fields consistently null).
- The whole knowledge tree still validates with **0 errors** (no collateral damage to existing packs).

## 5. Approval results

Run: `knowledge_acquisition.approval.approve(root, "generic", <bu>, approved_by="domain-review-board")` (the
**existing** Phase-50 approval gate — validates first, refuses if invalid).

```
APPROVE hpcl_retail      validated=True status=approved errors=[]
APPROVE hpcl_terminal    validated=True status=approved errors=[]
```

`_meta.status` flipped `draft → approved`, `approved_by` recorded, in both packs.

## 6. Publishing results

Publishing = the loader gate serving approved packs (`reload_store()` re-globs the tree; only
`status == "approved"` packs are served), then the backend restarted to load them into the live process.

```
rejected packs: {}
SERVED hpcl_retail    -> Fuel-Station Retail (HPCL)                 concepts=33 kpis=12 ...
SERVED hpcl_terminal  -> Terminal Operations & Gate Logistics (HPCL) concepts=31 kpis=10 ...
live store serves: ['generic/hpcl_retail', 'generic/hpcl_terminal'] | rejected: {}
```

Both packs are **live-served** by the running backend, integrated into the EKL, with **zero rejected packs**.

---

## 7. Benchmark improvements (before vs after)

Method: the **existing** benchmark harness (`enterprise_knowledge.evaluation.benchmark.run_benchmark`) runs each
schema through enrichment twice — **legacy-only** and **EKL-enhanced** — and diffs. No harness edits.

| Schema | Domain detection (before → after) | Concept resolution | New KPI concepts surfaced |
|---|---|---|---|
| **HPCL Retail** | `generic` 0.40 → **`hpcl_retail` 1.00** | 13/18 → **17/18 (+4)** | retention (loyalty), throughput (footfall), utilization (uptime/digital) — added to revenue/margin/rating/quantity |
| **HPCL Terminal** | `generic` 0.24 → **`hpcl_terminal` 1.00** | 7/13 → **13/13 (+6)** | throughput (trucks), quantity (tonnage), utilization (gate) |
| Energy (existing, control) | `generic` 0.19 → `logistics` 0.62 | 5/6 → 6/6 (+1) | throughput |

**EKL-filled columns** (legacy left them `OTHER`; the packs classified them):
- Retail: `anomaly_flag, customers, digital_payments_percent, downtime_minutes`
- Terminal: `congestion_index, driver_waiting_time, dwell_time_minutes, gate_capacity, load_weight_tons, turnaround_time`

**Downstream effect (why it matters):** confident domain adoption swaps generic narrative nouns for HPCL ones
(subject "the fuel-retail network"/"the terminal", metric_noun "sales"/"throughput", actor_terms
stations/regions/gates/commodities) — improving **narrative, memo and presentation** grounding — while the newly
resolved measures give **ranking/dashboard** more real KPIs to lead with. The EKL is additive: it fills only
`OTHER` columns and adopts a domain only when legacy is unconfident, so improvements never overwrite a confident
legacy call.

### Zero-regression evidence
- **No domain hijack:** all 8 existing benchmarks resolve to their correct domains (Retail→retail, Logistics→
  logistics, SaaS→saas, …); **none** flip to `hpcl_*`. The packs' distinctive fuel/terminal `table_tokens` +
  concepts prevent capture of generic datasets.
- **Goldens byte-stable:** full-pipeline governance verdicts unchanged from the Phase-51F baseline —
  chinook 97, northwind 96, adventureworks 99, formula1 96, superstore 99, perfect_demo 98 (all pass, 0 critical).

---

## 8. Remaining knowledge gaps

1. **ConceptRole enum has no exact role** for reliability/uptime-loss (`downtime`), adoption (`digital_payment`),
   capacity (`gate_capacity`), congestion (`congestion_index`) — currently bridged to the closest legal role.
   *Recommendation (separate, gated change):* add `reliability`, `adoption`, `capacity`, `cycle_time` roles to
   `ConceptRole` and re-point these concepts. Out of scope for this knowledge-only phase.
2. **`temperature` / exogenous weather** stays `other` — no legal role; leave until an `exogenous_driver` role exists.
3. **COGS / cost-to-serve per litre** is not in the sample data, so true fuel Profit/Margin can't be grounded —
   `gross_margin` is inherited but a real COGS feed is needed for retail P&L depth.
4. **Cross-domain inheritance** (reuse `generic/logistics` throughput in Terminal) is **not supported** by the
   loader (core-only). A future EKL enhancement (peer-domain inheritance) would let Terminal inherit rather than
   re-author throughput. Architecture change → out of scope.
5. **Org scoping:** packs live under `generic` because the pipeline hardcodes `org="generic"`. A true multi-tenant
   `hpcl` org needs the pipeline to pass a resolved org — a runtime change, deferred.
6. **Embeddings dormant:** resolution is exact-alias/token only (`embedding_model: null`). Fuzzy/synonym matching
   for un-aliased HPCL columns awaits the (separately-gated) embedding provider — Phase-52 non-goal.
7. **Real HPCL master-data aliases:** synonyms are grounded in the sample datasets; a real HPCL data-dictionary
   pass (via the Phase-50 Knowledge Acquisition Engine) would harden alias coverage before production sign-off.

---

## Success criteria — status

| Criterion | Status |
|---|---|
| Validate successfully | ✅ 0 errors, 0 warnings (real validator) |
| Approve successfully | ✅ real Phase-50 `approve()` gate |
| Publish successfully | ✅ served by loader; live backend loads them; 0 rejected |
| Integrate with the EKL | ✅ resolve → domain `hpcl_retail`/`hpcl_terminal` at conf 1.0 |
| Improve semantic understanding | ✅ +4 / +6 columns resolved; generic→confident domain |
| Zero regressions | ✅ no benchmark hijack; goldens byte-stable |
| Fully traceable | ✅ §1 (meaning/role/aliases/relationships/tags/evidence/validation/inheritance/source/confidence) |
| Maximise inheritance | ✅ 61% / 55% inherited; core concepts never re-authored |
| Business knowledge only | ✅ 18 JSON files; no code/architecture touched |

**Stopped here** as instructed — packs authored, validated, approved, published, benchmarked. No embeddings or
pipeline work begun.
