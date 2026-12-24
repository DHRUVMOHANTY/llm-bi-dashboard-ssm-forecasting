# HPCL Supply Chain & Distribution — Enterprise Knowledge Authoring Report (Phase 53G)

**Pack:** `generic/hpcl_supply_chain` · **Version:** 1.0.0 · **Status:** approved → published → **LIVE**
**Date:** 2026-07-03 · **Type:** pure Enterprise Knowledge authoring (no runtime / EKL / parser / governance / StoryPlan / embedding-provider changes)

This pack adds the downstream **distribution, inventory, warehousing, fulfilment and demand/supply-planning** layer that connects HPCL's refinery, pipeline, terminal, LPG, aviation and retail operations to the customer. It is the 8th HPCL knowledge pack and completes the "source → network → customer" arc.

---

## 1. Inheritance & Reuse (what was *not* re-authored)

Inherits **core modules only** — no peer pack is inherited (EKL never inherits peers):

`inherits: ["core/time", "core/geography", "core/finance", "core/assets", "core/people", "core/products"]`

Reused rather than duplicated:

| Reused concept | Source module | Used for |
|---|---|---|
| `revenue`, `cost` | core/finance | freight & carrying cost roll-up; service→revenue link |
| `customer` | core/people | ship-to / consignee dimension (via synonyms too) |
| `product`, `product_category` | core/products | SKU-level inventory & fill-rate dimension |
| `facility` | core/assets | originating supply site / plant / terminal |
| `region`, `city` | core/geography | network geography hierarchy |
| `period`, `fiscal_year`, `quarter`, `month` | core/time | trend / forecast calendar |

**Deliberate domain isolation from the existing `logistics` pack.** The `generic/logistics` pack already owns the transportation primitives — `throughput_volume`, `transit_loss`/`pipeline_loss`, `transit_time`/lead time, `carrier` (transporter/fleet/vendor) and `route` (lane/corridor), each at **exact-match confidence 1.0**. This pack **cedes all of those to logistics** and authors only the layer above them: inventory, warehousing, fulfilment/service (OTIF), dispatch quality, and demand/supply planning. No `carrier`, `route`, `transit_time` or `throughput_volume` concept is re-authored here.

---

## 2. Coverage

| Metric | Value |
|---|---|
| Own concepts | **33** (25 measures + 8 dimensions) |
| Effective concepts (incl. inherited) | 56 |
| Aliases (total) | **359** (density 6.4 — precise, not padded) |
| KPIs | **20** (full executive reasoning + data-quality per KPI) |
| Dimensions | 12 (8 own + 4 inherited) |
| Relationships | 36 (full demand→…→customer lifecycle) |
| Business rules | 18 |
| Glossary terms | 18 |
| Synonyms (exact booster) | 12 |
| Business events | 10 |
| **Overall coverage** | **0.907** |

Extra advisory deliverables (loader-safe, not consumed by the runtime): **KPI Dependency Graph**, **Business Events** (in `narratives.json`), and **Future Data Mapping** (`data_mapping.json`, SAP MM/WM/EWM/SD + Oracle SCM field names per concept).

### KPI set (20)
Inventory Turnover · Inventory Accuracy · Inventory Days · Carrying Cost · Order Fill Rate · OTIF · On-Time Delivery · Dispatch Accuracy · Shipment Accuracy · Transportation Cost · Fleet Utilization · Vehicle Utilization · Warehouse Utilization · Dock Utilization · Delivery Lead Time · Order Cycle Time · Backorder Rate · Demand Forecast Accuracy · Stockout Rate · Distribution Network Utilization.

*(Fleet Utilization and Vehicle Utilization are two KPIs over one `fleet_utilization` concept — the same reuse pattern as Availability/Equipment-Availability in the reliability pack.)*

### Lifecycle modelled (relationships)
`demand → demand_forecast_accuracy → safety_stock → reorder_point → supply → inventory_level → warehouse → order_fill_rate → shipment → transportation_cost / delivery → on_time_delivery → otif → customer → revenue`, with the material-movement sub-graph (`stock_transfer` / `movement_type` → `material_movement` → `inventory_level`). Acyclic (no relationship-cycle warnings).

---

## 3. Validation & Publishing

| Check | Result |
|---|---|
| Enterprise Validator — **errors** | **0** |
| Enterprise Validator — **warnings** | **0** |
| Approval (`_meta.status`) | approved |
| Published & gate-served | **yes** — appears in the served store |
| Packs rejected | 0 |
| Business units after publish | **13** (was 12) |

Concept roles all fall inside the closed `ConceptRole` enum (the Compatibility-Bridge guarantee): `inventory`, `outcome`, `tenure`, `cost`, `utilization`, `throughput`, `quantity`, `location`, `category`, `status`.

---

## 4. Embedding Improvements & Novel-Synonym Benchmark

Alias-level (name + aliases) surfaces feed the embedding index; `synonyms` feed exact recall. Rebuilt the offline index after authoring.

**Novel-synonym probe: 67 supply-chain surface forms** never written as-is but expected to resolve (SAP MM/WM/EWM/SD, Oracle SCM, ERP, Excel/Power BI, snake/camel, plurals, abbreviations):

| Metric | Value |
|---|---|
| Recall | **67 / 67 = 1.00** |
| Role accuracy | **1.00** |
| Method | 66 exact/alias, 1 embedding |
| **False positives** | **0** (17 negatives, incl. 5 logistics-owned columns: `carrier_name`, `lane`, `pipeline_loss`, `transit_days`, `shipped_volume`) |

One embedding collision was found and **fixed** during authoring: the concept originally named "Shipment / Dispatch" with a bare `shipment` alias pulled `shipped_volume` (a logistics column) via embedding. It was renamed **"Outbound Consignment"** and the bare alias removed — collision eliminated, recall unchanged. (Even before the fix it was not a real hijack: logistics owns `shipped_volume` at exact-1.0, which no embedding can beat — the fix is about isolated-pack precision, not live behaviour.)

---

## 5. Cross-Domain Benchmark — zero hijack

Ran all 8 industry benchmarks after publishing. Every industry still detects **its own** domain, with **byte-identical** improvement values to the pre-53G baseline:

| Industry | Domain detected | Conf | Δ vs baseline |
|---|---|---|---|
| Retail | retail | 1.00 | unchanged (footfall, sell_through) |
| Finance | finance | 1.00 | unchanged |
| Manufacturing | manufacturing | 0.94 | unchanged (downtime/scrap/yield) |
| Logistics | **logistics** | 0.69 | unchanged (pipeline_loss, transit_days) |
| SaaS | saas | 0.74 | unchanged |
| Healthcare | healthcare | 0.80 | unchanged (improvement 0) |
| Insurance | insurance | 0.68 | unchanged (improvement 0) |
| Energy | hpcl_pipeline | 0.92 | unchanged (line_loss) |

- **`hpcl_supply_chain` wins zero** benchmark industries.
- **No HPCL pack flip** on any non-energy industry.
- **Logistics stayed logistics** at the same 0.69 confidence and filled the same columns — the single most important isolation result, and the reason for ceding transportation primitives.

**Positive detection (own domain):** a synthetic supply-chain schema (`inventory_turnover, otif, order_fill_rate, stockout_rate, backorder_rate, dispatch_accuracy, carrying_cost, dock_utilization, demand_forecast_accuracy, warehouse` over tables `distribution / warehouse_inventory / fulfillment`) → **`hpcl_supply_chain`, confidence 1.0, 10/10 columns resolved.**

---

## 6. Regression Suite

**1190 passed / 3 failed** — identical to the standing baseline. The 3 failures are the three pre-existing, unrelated ones (`test_chinook_end_to_end_honest_narrative` wording; two `test_forecast_section` asyncio event-loop errors). Only one test line was updated: `test_ekl_evaluation_49` business-units assertion `12 → 13`. All goldens byte-stable.

---

## 7. Honest Scope & Knowledge Gaps

- **No live supply-chain dataset was loaded.** These results measure **knowledge-layer readiness** — validation, publishing, terminology recognition, domain detection and isolation. Dashboard / deck / memo **artifact quality is unmeasured** for this domain until a real dataset is connected.
- **Advisory deliverables are advisory.** Business events, data-quality rules and the KPI dependency graph are authored and stored but are **not yet consumed by a runtime engine**; they are documentation for a future narrative/anomaly engine.
- **Transportation primitives intentionally live in `logistics`.** `carrier`, `route`, `transit_time` and `throughput_volume` are not in this pack by design. A real carrier/route/transit column resolves to `logistics`; a real inventory/OTIF/fulfilment column resolves here. This is correct downstream behaviour but means neither pack alone is the "whole" supply chain — see §8.

---

## 8. Cross-Domain Integration & Future Extensions (documented, **not** implemented)

The brief asks to *document* future shared concepts without changing infrastructure. Two opportunities, both requiring a separately-reviewed phase because they touch `core/` and/or goldens:

1. **A `core/logistics_transport` shared module.** The transportation primitives currently split between the ontology-only `logistics` pack and this distribution pack (`carrier`, `route`, `transit_time`, `throughput_volume`, `shipment`, `vehicle`) are the natural candidates to promote into a shared core module that **both** `logistics` and `hpcl_supply_chain` (and pipeline/terminal/LPG/aviation) inherit — eliminating the current "cede to logistics" workaround and letting one pack own transport while another owns distribution, without duplication. `core/assets.asset_uptime` already proves the shared-measure pattern works.
2. **`hpcl_supply_chain` as the integration spine.** Its `facility`→`warehouse`→`distribution_hub`→`customer` network and `material_movement`/`stock_transfer` flow are the join points to terminal throughput, pipeline dispatch, refinery production and retail demand. A future phase could author explicit cross-pack relationships (e.g. terminal `dispatch` → supply_chain `material_movement`) once a shared-transport core exists.

Both are **deferred by design** — this is an authoring phase; core-module and cross-pack-inheritance changes belong in a reviewed infrastructure phase.

---

## 9. Files

`services/backend/knowledge/organizations/generic/hpcl_supply_chain/` — `ontology.json`, `kpis.json`, `dimensions.json`, `relationships.json`, `business_rules.json`, `synonyms.json`, `narratives.json` (+ business_events + kpi_dependency_graph), `glossary.json`, `_meta.json`, `data_mapping.json` (advisory).

**8 HPCL packs now live:** retail, terminal, pipeline, refinery, lpg, aviation, asset_mgmt, **supply_chain**.
