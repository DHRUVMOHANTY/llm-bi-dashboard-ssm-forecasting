# Enterprise CRM — Enterprise Knowledge Authoring Report (Phase 53K)

**Pack:** `generic/crm` · **Version:** 1.0.0 · **Status:** approved → published → **LIVE**
**Date:** 2026-07-04 · **Type:** pure Enterprise Knowledge authoring (no runtime / EKL / parser / governance / StoryPlan / embedding-provider changes)

The first **non-HPCL, industry-neutral** pack in the layer. It teaches the platform **Customer Relationship Management** intelligence — customer analytics, sales pipeline and funnel, dealer/distributor/channel management, service operations and support, and customer intelligence (retention, churn, lifetime value, loyalty, advocacy). It is designed to work for **any enterprise running a CRM system** (Salesforce, Dynamics 365, SAP CRM/C4C, Oracle CX, HubSpot, Zoho), not a specific company.

---

## 1. Inheritance & Reuse (what was *not* re-authored)

Inherits **core modules only**:

`inherits: ["core/time", "core/geography", "core/finance", "core/people", "core/products"]`

**This pack reuses — and does not duplicate — the shared party and money concepts:**

| Reused concept | Source | Used for |
|---|---|---|
| `customer` (client / buyer / customer_name / account_holder) | core/people | the individual buyer — CRM adds the org-level `account` and the person-level `contact` *around* it, never a second "customer" |
| `employee` | core/people | the generic person behind the CRM `sales_representative` / `support_agent` roles |
| `revenue`, `cost` | core/finance | the money that lifetime value and pipeline convert into |
| `product` | core/products | the thing that is cross-sold / upsold |
| `region`, `period` | core/geography, core/time | territory roll-up and the reporting / cohort calendar |

**The "Customer" concept in the brief is deliberately NOT authored** — `core/people.customer` already owns it. CRM instead authors the structure a CRM system wraps around a customer: the **account** (organisation record), the **contact** (individual person), and the **customer_segment**. This is the same reuse discipline retail used when it de-duplicated `product` into `core/products`.

### Domain isolation — CRM overlaps Retail, SaaS, Finance, Supply Chain and Procurement
Four deliberate choices kept it disjoint, each verified in §5:
- **No `customer` / `order` / `sales` / `store` / `product` table-tokens** (owned by Retail) — CRM uses `crm`, `lead`, `opportunity`, `sales_pipeline`, `contact`, `ticket`, `case`, `dealer`, `churn`, `retention`, `nps`, `loyalty`, `prospect`.
- **No bare `pipeline` table-token** — that belongs to Energy / `hpcl_pipeline`; CRM uses `sales_pipeline` / `sales_funnel` so the Energy benchmark is untouched.
- **No `account` / `ledger` / `gl` tokens** — CRM's account concept uses CRM-specific surfaces (`customer_account`, `key_account`, `named_account`), leaving the Finance benchmark on `generic/finance`.
- **`sales_representative` and `support_agent` avoid the `core/people.employee` aliases** (`salesperson`, `rep_name`) — so they specialise the person role without shadowing it. The SaaS overlap (churn / NPS) resolves in SaaS's favour on its own table because SaaS owns the `subscriptions` token and four exclusive columns (see §5).

Two shadows were found and fixed during authoring (see §4).

---

## 2. Coverage

| Metric | Value |
|---|---|
| Own concepts | **38** (20 measures + 18 dimensions) |
| Effective concepts (incl. inherited) | 58 |
| Aliases (total) | **318** (density 5.5) |
| KPIs | **20** (full executive reasoning + data-quality per KPI) |
| Dimensions | 20 (18 own + region + period) |
| Relationships | 40 (the full Lead → Opportunity → Customer → Service → Retention → Loyalty → Business Value chain) |
| Business rules | 15 |
| Glossary terms | 18 |
| Synonyms (exact booster) | 14 |
| Business events | 10 |
| **Overall coverage** | **0.931** |

Extra advisory deliverables (loader-safe): **KPI Dependency Graph**, **Business Events**, **Future Data Mapping** (`data_mapping.json` — Salesforce / Dynamics / SAP CRM / Oracle CX / HubSpot / Zoho / Excel / Power BI field names per concept).

### KPI set (20)
Customer Acquisition · Customer Retention · Customer Churn · Customer Lifetime Value · Net Promoter Score · Customer Satisfaction · Complaint Rate · Complaint Resolution Time · First Contact Resolution · Repeat Customers · Conversion Rate · Lead Conversion · Dealer Performance · Sales Pipeline Value · Average Deal Size · Sales Win Rate · Upsell Rate · Cross Sell Rate · Customer Engagement · Service SLA Compliance.

### Dimensions (18 own)
account · contact · customer_segment · lead · prospect · opportunity · sales_pipeline · sales_representative · sales_territory · dealer · distributor · channel_partner · case (support ticket / service request) · escalation · support_agent · customer_interaction · customer_journey · loyalty_program.

---

## 3. Validation & Publishing

| Check | Result |
|---|---|
| Enterprise Validator — **errors** | **0** |
| Enterprise Validator — **warnings** | **0** |
| Published & gate-served | **yes** (verified live after backend restart) |
| Packs rejected | 0 |
| Business units after publish | **17** (was 16) |

Concept roles all fall inside the closed `ConceptRole` enum: `quantity`, `retention`, `revenue`, `rating`, `outcome`, `tenure`, `performance`, `category`, `status`, `location`.

---

## 4. Embedding Improvements, Novel-Synonym Benchmark & the two fixes

**Novel-synonym probe: 107 CRM surface forms** (Salesforce / Dynamics / SAP CRM / Oracle CX / HubSpot / Zoho / Excel / Power BI plus common CRM abbreviations):

| Metric | Value |
|---|---|
| Recall | **107 / 107 = 1.00** |
| Role accuracy | **1.00** |
| **False positives** | **0** (15 genuinely-foreign negatives — refinery/pipeline/asset/procurement/gibberish tokens — all correctly left unresolved) |

**The two warnings, found and fixed:**
1. **`sales_territory` shadowed a core alias.** Its `territory` alias normalised onto `core/geography.region`'s inherited `territory` surface. Fixed by dropping the bare `territory` alias (keeping `sales_territory` / `sales_zone` / `territory_code` / `coverage_area` / `sales_patch` / `sales_area`).
2. **`loyalty_program` referenced a non-concept in its hierarchy.** The hierarchy level `loyalty_tier` is an alias, not a concept. Fixed by setting the hierarchy to `["customer_segment", "loyalty_program"]`.
→ **0 warnings.**

---

## 5. Cross-Domain Benchmark — zero hijack, SaaS churn/NPS protected

Every industry still detects **its own** domain, **byte-identical** to the pre-53K baseline — including the SaaS benchmark, the acid test for this pack (SaaS and CRM both speak churn / retention / NPS):

| Industry | Domain detected | Conf | Δ vs baseline |
|---|---|---|---|
| Retail | retail | 1.00 | unchanged |
| Finance | finance (generic/finance) | 1.00 | unchanged |
| Manufacturing | manufacturing | 0.94 | unchanged |
| Logistics | logistics | 0.69 | unchanged |
| **SaaS** | **saas** | **0.74** | **unchanged** |
| Healthcare | healthcare | 0.80 | unchanged |
| Insurance | insurance | 0.68 | unchanged |
| Energy | hpcl_pipeline | 0.92 | unchanged |

- **`crm` wins zero** benchmark industries; **no benchmark flip** on any industry (`crm_wins = []`, `any_flip = {}`).
- **The SaaS benchmark stayed on `generic/saas`.** On the `subscriptions` table, CRM ties SaaS only on `churn_rate` (both own the exact alias), but SaaS carries the `subscriptions` table-token and four exclusive columns (`monthly_charges`, `annual_recurring_revenue`, `active_subscriptions`, `tier`), so SaaS resolves more and wins the domain decisively. This was the primary design risk of the phase and it was contained by construction, then measured.

**Positive detection (own domain):** a synthetic CRM schema (`customer_churn_rate, customer_retention_rate, customer_lifetime_value, net_promoter_score, sales_win_rate, sales_pipeline_value, lead_conversion, first_contact_resolution, customer_satisfaction, opportunity` over tables `crm / opportunities / cases`) → **`crm`, confidence 1.0, 10/10 columns resolved.**

---

## 6. Regression Suite

**1190 passed / 3 failed** — identical to the standing baseline (the 3 failures are the pre-existing `test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`, unrelated to knowledge). Two `test_ekl_evaluation_49` assertions were updated: business-units `16 → 17`, and the "reference pack has highest coverage" test now excludes `generic/crm` as a fully-authored peer (the same treatment the `generic/hpcl_*` peers already receive — the test's intent is "reference beats *ontology-only* packs", and CRM is not ontology-only). All goldens byte-stable.

---

## 7. Honest Scope & Knowledge Gaps

- **No live CRM dataset was loaded** — knowledge-layer readiness only; dashboard/deck/memo artifact quality is unmeasured for this domain.
- **Marketing is intentionally out of scope.** There is no marketing pack to hijack, and CRM stops at the sales/service boundary (lead → opportunity → service → loyalty). Campaign / attribution / channel-mix analytics would be a separate, adjacent pack.
- **CLV is a single blended measure**, not a cohort/predictive model — the predictive-CLV, cohort-retention-curve and propensity vocabulary is a future extension.
- **Sub-second service metrics (AHT, transfer rate, abandonment)** and **quota/commission** vocabulary are not authored — candidate extensions for a deeper service-ops or sales-ops pack.
- **Advisory deliverables are advisory** — business events / DQ rules / dependency graph are stored, not yet consumed by a runtime engine.

---

## 8. Cross-Domain Integration & Future Extensions (documented, **not** implemented)

1. **A `core/customer` (or `core/parties+`) promotion.** `account`, `contact`, `customer_segment` and the acquisition/retention/CLV measures are genuinely universal — they recur in Retail, SaaS and any B2C/B2B pack. A future shared-core module would let every commercial pack express the customer relationship in one vocabulary, and would let SaaS `churn_rate` and CRM `customer_churn_rate` reconcile explicitly rather than tie.
2. **CRM → Finance as a value spine.** `customer_lifetime_value` and `sales_pipeline_value` drive `revenue`; `customer_churn_rate` erodes it. Once a shared finance-exec core exists (recommended in the maturity report), explicit CRM-operational → financial-outcome relationships become the highest-value cross-pack link on the commercial side.
3. **CRM ↔ Retail dealer/channel bridge.** CRM's `dealer` / `distributor` / `channel_partner` and Retail's `outlet` describe the same physical network from the relationship vs the point-of-sale angle — a future channel dimension could unify them.

All deferred by design — this is an authoring phase.

---

## 9. Files

`services/backend/knowledge/organizations/generic/crm/` — `ontology.json`, `kpis.json`, `dimensions.json`, `relationships.json`, `business_rules.json`, `synonyms.json`, `narratives.json` (+ business_events + kpi_dependency_graph), `glossary.json`, `_meta.json`, `data_mapping.json` (advisory).

**12 published packs now live:** the 11 HPCL packs (retail, terminal, pipeline, refinery, lpg, aviation, asset_mgmt, supply_chain, procurement, esg_hse, finance) **+ the first industry-neutral pack, `crm`.**
