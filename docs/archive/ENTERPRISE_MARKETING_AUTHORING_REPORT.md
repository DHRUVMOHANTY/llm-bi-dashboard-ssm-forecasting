# Enterprise Marketing — Enterprise Knowledge Authoring Report (Phase 53L)

**Pack:** `generic/marketing` · **Version:** 1.0.0 · **Status:** approved → published → **LIVE**
**Date:** 2026-07-04 · **Type:** pure Enterprise Knowledge authoring (no runtime / EKL / parser / governance / StoryPlan / embedding-provider changes)

The second **non-HPCL, industry-neutral** pack in the layer (after `generic/crm`). It teaches the platform **Marketing & Commercial Growth** intelligence — campaign performance, paid media and advertising, demand generation and lead quality, promotions and offers, brand and market share, digital marketing, and the acquisition economics (CAC, ROAS, ROI) that tie marketing to revenue. It is designed to work **across retail, telecom, banking, manufacturing, energy and SaaS**, not a specific company, and stack cleanly next to the CRM pack it most overlaps.

---

## 1. Inheritance & Reuse (what was *not* re-authored)

Inherits **core modules only**:

`inherits: ["core/time", "core/geography", "core/finance", "core/people", "core/products"]`

**This pack reuses — and does not duplicate — the shared money, party and product concepts:**

| Reused concept | Source | Used for |
|---|---|---|
| `revenue`, `cost` | core/finance | the money marketing spend converts into and is measured against (the value spine) |
| `brand` | core/products | the brand that **brand awareness** and **market share** are measured for — *referenced as a dimension, never re-authored* |
| `customer` | core/people | the acquired party at the end of the acquisition funnel (`marketing_acquisition → customer → revenue`) |
| `product` | core/products | the thing a campaign or promotion sells |
| `region`, `period` | core/geography, core/time | regional share roll-up and the campaign reporting / pacing calendar |

**`brand` is deliberately NOT authored** — `core/products.brand` already owns it. Authoring a marketing `brand` concept would have *shadowed* the inherited one (a validator warning). Marketing instead references it as a dimension (the same discipline CRM used for `region`/`period`).

### Domain isolation — Marketing overlaps CRM, Retail, Finance and SaaS
The brief's hardest constraint: marketing shares vocabulary with the CRM pack (now live), retail, finance and SaaS. Isolation was achieved **by construction** — marketing never claims a surface another pack already owns:

- **CRM owns the sales-funnel and engagement surfaces**, so marketing uses *marketing-specific* forms: `campaign_conversion_rate`/`cvr` (not bare `conversion_rate`), `marketing_lead_conversion` (not `lead_conversion`), `marketing_acquisition`/`marketing_sourced_customers` (not `customer_acquisition`/`new_customers`), `campaign_engagement_rate`/`open_rate` (not `engagement_rate`/`engagement_score`), and `mql_count`/`sql_count` (not the bare `mql`/`sql` that CRM's `lead`/`prospect` own).
- **Retail owns `discount`/`markdown`/`promo`**, so marketing's promotion construct uses `promotion`/`promotional_campaign`/`offer`/`coupon`/`coupon_code` and never `discount`/`promo`/`markdown`.
- **core/finance owns `spend`/`budget`/`plan`**, so marketing's media cost uses `ad_spend`/`advertising_spend`/`media_spend` and never bare `spend`.
- **core/geography owns `zone`/`area`/`territory`/`location`**, so marketing's channel/audience/source dimensions avoid all four.
- **SaaS owns the `subscriptions` token and its columns** (`monthly_charges`, `annual_recurring_revenue`, `active_subscriptions`, `tier`), which marketing does not touch.

No shadow warnings were produced (see §3) — the routing-around was complete on the first validate.

---

## 2. Coverage

| Metric | Value |
|---|---|
| Own concepts | **37** (23 measures + 14 dimensions) |
| Effective concepts (incl. inherited) | 57 |
| Aliases (total) | **303** (density 5.3) |
| KPIs | **20** (full executive reasoning + data-quality per KPI) |
| Dimensions | 17 (14 own + brand + region + period) |
| Relationships | 40 (the full Campaign → Impressions → Clicks → Conversion → Leads → Acquisition → Customer → Revenue → Market Share chain) |
| Business rules | 15 |
| Glossary terms | 17 |
| Synonyms (exact booster) | 14 |
| Business events | 10 |
| **Overall coverage** | **0.925** |

Extra advisory deliverables (loader-safe): **KPI Dependency Graph**, **Business Events**, **Future Data Mapping** (`data_mapping.json` — Google Analytics / Adobe Analytics / Meta Ads / Google Ads / LinkedIn / Salesforce Marketing Cloud / HubSpot / Marketo / SAP Marketing / Oracle Marketing / Excel / Power BI field names per concept).

### KPI set (20)
Campaign ROI · Marketing ROI · Customer Acquisition Cost · Return On Ad Spend · Conversion Rate · Lead Conversion · Click Through Rate · Cost Per Click · Cost Per Lead · Customer Acquisition · Engagement Rate · Campaign Reach · Brand Awareness · Market Share · Lead Quality · Marketing Qualified Leads · Sales Qualified Leads · Promotion Effectiveness · Coupon Redemption Rate · Digital Marketing Score.

*(Plus three supporting volume measures — Advertising Spend, Impressions, Clicks — the denominators behind ROAS, CTR and CPC.)*

### Dimensions (14 own)
campaign · campaign_type · marketing_channel · ad_group · ad_creative · audience_segment · traffic_source · lead_source · promotion · coupon · keyword · landing_page · referral · affiliate.

---

## 3. Validation & Publishing

| Check | Result |
|---|---|
| Enterprise Validator — **errors** | **0** |
| Enterprise Validator — **warnings** | **0** |
| Published & gate-served | **yes** (verified live) |
| Packs rejected | 0 |
| Business units after publish | **18** (was 17) |

Concept roles all fall inside the closed `ConceptRole` enum: `outcome`, `cost`, `quantity`, `rating`, `performance`, `category`, `location`.

---

## 4. Embedding Improvements, Novel-Synonym Benchmark & False-Positive Analysis

**Novel-synonym probe: 128 marketing surface forms** (Google/Adobe analytics, Meta/Google/LinkedIn ad platforms, HubSpot/Marketo/SFMC, plus the common marketing abbreviations CAC/CPA/ROAS/CTR/CPC/CPL/CVR/MQL/SQL/ROMI):

| Metric | Value |
|---|---|
| Recall | **128 / 128 = 1.00** |
| Role accuracy | **1.00** |
| Method | 100% exact-alias (deterministic, embedding not needed for authored surfaces) |

**False positives — honest analysis.** Of 16 genuinely-foreign negatives (refinery / pipeline / asset / procurement / gibberish tokens, plus CRM and retail concepts the marketing index should *not* over-reach), **15 were correctly left unresolved**. The single resolution was the bare token `sell_through` matching the **inherited `core/people.Customer`** via the embedding fallback (conf 0.786) — **not a marketing concept**. This is a shared-core artifact, not a marketing defect:

- The CRM pack's isolated index does the same on `sell_through` (→ its own `Cross Sell Rate`, 0.849) — the embedding fallback fires for any single foreign token given a forced domain confidence of 1.0.
- It is **inert in the live pipeline**: `sell_through` only appears on a *retail* table, where retail owns the exact alias (conf 1.0) and the domain gate selects retail. The cross-domain benchmark confirms this — retail still resolves `sell_through` and stays `retail` (§5).

**No marketing-authored concept produced a false positive.**

---

## 5. Cross-Domain Benchmark — zero hijack (incl. the live CRM pack)

Every industry still detects **its own** domain, **byte-identical** to the pre-53L baseline:

| Industry | Domain detected | Conf | Δ vs baseline |
|---|---|---|---|
| Retail | retail | 1.00 | unchanged |
| Finance | finance (generic/finance) | 1.00 | unchanged |
| Manufacturing | manufacturing | 0.94 | unchanged |
| Logistics | logistics | 0.69 | unchanged |
| SaaS | saas | 0.74 | unchanged |
| Healthcare | healthcare | 0.80 | unchanged |
| Insurance | insurance | 0.68 | unchanged |
| Energy | hpcl_pipeline | 0.92 | unchanged |

- **`marketing` wins zero** benchmark industries; **no benchmark flip** on any industry (`marketing_wins = []`, `any_flip = {}`).
- **The acid test — the live CRM pack.** Because CRM is now live and marketing overlaps it most, the real risk was marketing hijacking a CRM schema. It does not: the synthetic CRM schema (`customer_churn_rate, customer_retention_rate, customer_lifetime_value, net_promoter_score, sales_win_rate, sales_pipeline_value, lead_conversion, first_contact_resolution, customer_satisfaction, opportunity` over tables `crm / opportunities / cases`) still resolves to **`crm`, confidence 1.0**. Marketing's isolation from CRM was contained by construction, then measured.

**Positive detection (own domain):** a synthetic marketing schema (`campaign_roi, return_on_ad_spend, click_through_rate, cost_per_click, customer_acquisition_cost, campaign_conversion_rate, marketing_qualified_leads, ad_spend, impressions, clicks` over tables `campaigns / ads / promotions`) → **`marketing`, confidence 1.0, 10/10 columns resolved.**

---

## 6. Regression Suite

**Standing baseline held — only the 3 pre-existing failures remain** (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`, all unrelated to knowledge). Two `test_ekl_evaluation_49` assertions were updated: business-units `17 → 18`, and the "reference pack has highest coverage" test now also excludes `generic/marketing` as a fully-authored peer (the same treatment `generic/hpcl_*` and `generic/crm` already receive — the test's intent is "reference beats *ontology-only* packs", and marketing is not ontology-only). All goldens byte-stable.

---

## 7. Honest Scope & Knowledge Gaps

- **No live marketing dataset was loaded** — knowledge-layer readiness only; dashboard/deck/memo artifact quality is unmeasured for this domain.
- **Attribution is a business rule, not a model.** The pack enforces *single-model, single-window* attribution (an `error`-severity rule) but does not implement multi-touch attribution math — that is a runtime concern.
- **CLV lives in CRM, not here.** Marketing owns `customer_acquisition_cost`; the lifetime value it must be compared against is `core`-adjacent and authored in `generic/crm`. A shared `core/customer` would let CAC:CLV reconcile explicitly across the two packs (see §8).
- **Promotion effectiveness is incremental-lift by definition, not a market-mix model.** MMM / media-mix optimisation vocabulary is a future extension.
- **Advisory deliverables are advisory** — business events / DQ rules / dependency graph are stored, not yet consumed by a runtime engine.

---

## 8. Cross-Domain Integration & Future Extensions (documented, **not** implemented)

1. **A `core/customer` promotion would let Marketing ↔ CRM reconcile.** Marketing's `customer_acquisition_cost` and CRM's `customer_lifetime_value` are two ends of the same unit economics; today they live in separate packs and only meet in prose. A shared customer core would let the platform assert CAC < CLV as a first-class relationship.
2. **Marketing → Finance value spine.** `marketing_roi`, `return_on_ad_spend` and `market_share` all drive `revenue`; once a shared finance-exec core exists, explicit marketing-efficiency → financial-outcome links become the highest-value cross-pack edge on the growth side.
3. **Marketing ↔ CRM funnel bridge.** Marketing's `marketing_qualified_leads` / `sales_qualified_leads` hand off directly to CRM's `lead` / `prospect` / `opportunity`. A shared lead-lifecycle vocabulary would make the marketing-to-sales funnel one continuous, attributable chain rather than two adjacent ones.

All deferred by design — this is an authoring phase.

---

## 9. Files

`services/backend/knowledge/organizations/generic/marketing/` — `ontology.json`, `kpis.json`, `dimensions.json`, `relationships.json`, `business_rules.json`, `synonyms.json`, `narratives.json` (+ business_events + kpi_dependency_graph), `glossary.json`, `_meta.json`, `data_mapping.json` (advisory).

**13 published packs now live:** the 11 HPCL packs (retail, terminal, pipeline, refinery, lpg, aviation, asset_mgmt, supply_chain, procurement, esg_hse, finance) **+ the two industry-neutral packs, `crm` and `marketing`.**
