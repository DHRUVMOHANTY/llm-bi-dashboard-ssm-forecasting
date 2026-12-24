# HPCL Procurement & Vendor Management — Enterprise Knowledge Authoring Report (Phase 53H)

**Pack:** `generic/hpcl_procurement` · **Version:** 1.0.0 · **Status:** approved → published → **LIVE**
**Date:** 2026-07-04 · **Type:** pure Enterprise Knowledge authoring (no runtime / EKL / parser / governance / StoryPlan / embedding-provider changes)

This pack teaches the platform enterprise **procurement and vendor management** — strategic sourcing, tenders (RFQ/RFP), contracts, purchase requisitions and orders, goods receipts, supplier invoices and three-way matching, spend and savings, supplier performance and risk. It is the 9th HPCL knowledge pack and the upstream counterpart to the Phase 53G supply-chain pack (source-to-pay feeding plan-to-deliver).

---

## 1. Inheritance & Reuse (what was *not* re-authored)

Inherits **core modules only** — no peer pack is inherited:

`inherits: ["core/time", "core/geography", "core/finance", "core/assets", "core/products"]`

Reused rather than duplicated:

| Reused concept | Source module | Used for |
|---|---|---|
| `cost`, `revenue` | core/finance | spend & savings roll-up into total cost |
| `product` | core/products | purchased material / item dimension |
| `facility` | core/assets | receiving plant / site / depot |
| `region` | core/geography | vendor / delivery geography |
| `period`, `fiscal_year`, `quarter`, `month` | core/time | spend / savings / performance trend |

**`core/people` was deliberately dropped from inheritance.** It was initially included, but the pack references neither `customer` nor `employee`, and `core/people.customer` carries an alias `buyer` that collided with this pack's own `buyer` concept — producing a shadow warning. Removing the unused inheritance eliminated the warning and is cleaner: the procurement `buyer` (category manager) is authored here as its own concept.

**Domain isolation — what procurement cedes.** Procurement overlaps money (finance), inbound flow (supply chain) and receiving (asset management). This pack:
- **Cedes `cost` / `spend` / `variance` / `budget` to `core/finance`** — no bare `spend`, `amount`, `cost`, `variance` or `margin` aliases; procurement spend/savings/PPV are authored as compound, procurement-specific measures that *roll up into* core `cost`.
- **Cedes inbound-logistics primitives to `supply_chain`** — no `goods_receipt`/`goods_issue` bare aliases (those belong to supply_chain's `material_movement`); the GRN concept uses `grn`/`material_receipt`/`goods_receipt_note` instead. `supplier_lead_time` is authored distinctly from supply_chain's `delivery_lead_time`.

---

## 2. Coverage

| Metric | Value |
|---|---|
| Own concepts | **33** (20 measures + 13 dimensions) |
| Effective concepts (incl. inherited) | 53 |
| Aliases (total) | **320** (density 6.0 — precise, not padded) |
| KPIs | **20** (full executive reasoning + data-quality per KPI) |
| Dimensions | 16 (13 own + 3 inherited) |
| Relationships | 37 (full procure-to-pay lifecycle) |
| Business rules | 15 |
| Glossary terms | 18 |
| Synonyms (exact booster) | 12 |
| Business events | 10 |
| **Overall coverage** | **0.935** |

Extra advisory deliverables (loader-safe, not consumed by the runtime): **KPI Dependency Graph**, **Business Events** (in `narratives.json`), and **Future Data Mapping** (`data_mapping.json`, SAP MM / Ariba / SRM + Oracle Procurement/Fusion field names per concept).

### KPI set (20)
Procurement Spend · Cost Savings · PO Cycle Time · Procurement Lead Time · Supplier Lead Time · Contract Compliance · Supplier Performance Score · Vendor Rating · On-Time Supplier Delivery · Invoice Match Rate · Three-Way Match Rate · Spend Under Contract · Purchase Price Variance · Supplier Defect Rate · Vendor Risk Score · Supplier Diversity · Emergency Procurement Rate · Procurement Compliance · Average Procurement Cost · Category Savings.

### Lifecycle modelled (relationships)
`purchase_requisition → sourcing_event → quotation → vendor → purchase_order → goods_receipt → invoice → payment_terms`, with `purchase_order → procurement_spend → cost`, the savings chain (`contract_compliance → spend_under_contract → cost_savings → cost`) and the supplier chain (`supplier_lead_time → on_time_supplier_delivery / supplier_defect_rate → supplier_performance_score → vendor_rating → vendor_status`). Acyclic (no relationship-cycle warnings).

---

## 3. Validation & Publishing

| Check | Result |
|---|---|
| Enterprise Validator — **errors** | **0** |
| Enterprise Validator — **warnings** | **0** |
| Approval (`_meta.status`) | approved |
| Published & gate-served | **yes** |
| Packs rejected | 0 |
| Business units after publish | **14** (was 13) |

Concept roles all fall inside the closed `ConceptRole` enum: `cost`, `outcome`, `tenure`, `rating`, `category`, `status`.

---

## 4. Embedding Improvements & Novel-Synonym Benchmark

**Novel-synonym probe: 74 procurement surface forms** never written as-is but expected to resolve (SAP MM/Ariba/SRM, Oracle Procurement/Fusion, ERP, Excel/Power BI, abbreviations):

| Metric | Value |
|---|---|
| Recall | **74 / 74 = 1.00** |
| Role accuracy | **1.00** |
| Method | 74 exact/alias |
| **False positives** | **0** (15 genuinely-foreign negatives: office/badge/printer/locker/cafeteria/parking/uuid + cross-domain healthcare/insurance/SaaS terms) |

**A note on honest negative-set design.** An earlier run flagged 4 "false positives" — `net_sales`→Revenue, `gross_margin`→Gross Margin, `oee_pct`→Asset Uptime, `invoice_number`→Supplier Invoice. On inspection none was a procurement-pack false positive: the first three are **inherited-core** resolutions (`core/finance` and `core/assets` correctly resolving their own business terms — behaviour present in *every* pack that inherits those modules and confirmed not to alter domain detection), and `invoice_number` is a **real procurement column** that this pack's `invoice` concept resolves **correctly** (it was wrongly placed in the negative set). The negative set was corrected to genuinely-foreign, non-core tokens — apples-to-apples with the prior 8 packs — yielding a true **0 procurement-introduced false positives**.

---

## 5. Cross-Domain Benchmark — zero hijack

Every industry still detects **its own** domain, **byte-identical** to the pre-53H baseline:

| Industry | Domain detected | Conf | Δ vs baseline |
|---|---|---|---|
| Retail | retail | 1.00 | unchanged (footfall, sell_through) |
| Finance | finance | 1.00 | unchanged |
| Manufacturing | manufacturing | 0.94 | unchanged |
| Logistics | logistics | 0.69 | unchanged |
| SaaS | saas | 0.74 | unchanged |
| Healthcare | healthcare | 0.80 | unchanged (improvement 0) |
| Insurance | insurance | 0.68 | unchanged (improvement 0) |
| Energy | hpcl_pipeline | 0.92 | unchanged |

- **`hpcl_procurement` wins zero** benchmark industries; **no HPCL pack flip** on any non-energy industry.
- Procurement has **no benchmark among the eight**, and none of its vocabulary (vendor, PO, RFQ, invoice, GRN, PPV, contract, buyer) appears in any benchmark schema — so hijack risk was structurally low, and the finance benchmark in particular was protected by ceding `cost`/`spend`/`variance` to `core/finance`. Measured and confirmed.

**Positive detection (own domain):** a synthetic procurement schema (`procurement_spend, cost_savings, contract_compliance, vendor_rating, purchase_price_variance, on_time_supplier_delivery, three_way_match_rate, vendor_risk_score, purchase_order, vendor` over tables `purchase_orders / vendor_spend / procurement`) → **`hpcl_procurement`, confidence 1.0, 10/10 columns resolved.**

---

## 6. Regression Suite

**1190 passed / 3 failed** — identical to the standing baseline (the 3 failures are the pre-existing, unrelated ones). Only the `test_ekl_evaluation_49` business-units assertion was updated `13 → 14`. All goldens byte-stable.

---

## 7. Honest Scope & Knowledge Gaps

- **No live procurement dataset was loaded.** These results measure **knowledge-layer readiness** — validation, publishing, terminology recognition, domain detection and isolation. Dashboard / deck / memo **artifact quality is unmeasured** for this domain until a real dataset is connected.
- **Advisory deliverables are advisory.** Business events, data-quality rules and the KPI dependency graph are authored and stored but are **not yet consumed by a runtime engine**.
- **Cross-pack synonyms are intentional, not duplication.** `procurement_lead_time` exists here as a distinct concept (procure-to-pay) while `supply_chain` uses it as an alias of `delivery_lead_time`; both are legitimate in their domain. A real column resolves to whichever domain is detected — correct downstream behaviour.

---

## 8. Cross-Domain Integration & Future Extensions (documented, **not** implemented)

Consistent with the deferred opportunities noted in Phases 53F/53G, and requiring a separately-reviewed infrastructure phase because they touch `core/` and/or goldens:

1. **A `core/sourcing_commerce` shared module.** The transactional commerce primitives shared across procurement and sales (`vendor`/`customer` as counterparties, `purchase_order`/`sales_order`, `invoice`, `payment_terms`, `contract`) are natural candidates to promote into a shared core module so procurement, supply_chain and a future order-management pack inherit one definition instead of each re-authoring — and so `vendor` and `logistics.carrier` stop overlapping ad hoc.
2. **Procurement ↔ Supply Chain integration spine.** This pack's `goods_receipt` → supply_chain's `material_movement` / `inventory_level`, and `supplier_lead_time` → supply_chain's `safety_stock`, are the explicit source-to-pay → plan-to-deliver join points. A future phase could author cross-pack relationships once a shared-commerce core exists.
3. **Procurement ↔ Asset Management.** Capital and MRO procurement (`procurement_type`) links to asset_mgmt's `spare_part` / `work_order` — a documented but unbuilt bridge.

Both classes of change are **deferred by design** — this is an authoring phase.

---

## 9. Files

`services/backend/knowledge/organizations/generic/hpcl_procurement/` — `ontology.json`, `kpis.json`, `dimensions.json`, `relationships.json`, `business_rules.json`, `synonyms.json`, `narratives.json` (+ business_events + kpi_dependency_graph), `glossary.json`, `_meta.json`, `data_mapping.json` (advisory).

**9 HPCL packs now live:** retail, terminal, pipeline, refinery, lpg, aviation, asset_mgmt, supply_chain, **procurement**.
