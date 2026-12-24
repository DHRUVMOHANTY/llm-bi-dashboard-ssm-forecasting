# HPCL Finance & Commercial Intelligence — Enterprise Knowledge Authoring Report (Phase 53J)

**Pack:** `generic/hpcl_finance` · **Version:** 1.0.0 · **Status:** approved → published → **LIVE**
**Date:** 2026-07-04 · **Type:** pure Enterprise Knowledge authoring (no runtime / EKL / parser / governance / StoryPlan / embedding-provider changes)

The final HPCL pack. It teaches the platform **executive financial and commercial intelligence** — profitability (EBIT/EBITDA/net profit and their margins), revenue growth, budgeting and forecasting, working capital and the cash conversion cycle, cash flow, capex/opex, capital returns (ROCE/ROI), balance-sheet items (inventory value, receivables, payables) and a composite financial-health view. Unlike accounting software, it models the CFO-level *interpretation* of finance and is the layer that connects operational KPIs from the other ten packs into financial business outcomes.

---

## 1. Inheritance & Reuse (what was *not* re-authored)

Inherits **core modules only**:

`inherits: ["core/time", "core/geography", "core/finance"]`

**This pack reuses — and does not duplicate — the entire `core/finance` base:** `revenue`, `cost`, `gross_profit`, `gross_margin`, `budget`, `budget_variance`, `cost_centre`. Two of the 20 KPIs (**Gross Margin**, **Budget Variance**) are authored directly against those inherited core concepts; the rest of the pack builds the executive layer *above* them and links back to them in relationships (`revenue → operating_profit`, `procurement/opex → cost`, `forecast_accuracy → budget_variance`).

| Reused concept | Source | Used for |
|---|---|---|
| `revenue`, `cost`, `gross_profit`, `gross_margin` | core/finance | the base of every profitability and margin measure |
| `budget`, `budget_variance` | core/finance | budgeting / variance (a KPI reuses `budget_variance`) |
| `cost_centre` | core/finance | the cost dimension (a profit-centre parent) |
| `region`, `period` | core/geography, core/time | regional roll-up and the fiscal calendar |

**Domain isolation — the hardest of all packs, because finance overlaps everything.** Two deliberate design choices kept it disjoint:
- **It does not re-author `account_balance` / `ledger_account`** (owned by the ontology-only `generic/finance` pack) and **uses no `ledger` / `account` / `gl` / `journal` / `balance` / `sales` table-tokens.** This is what keeps the **Finance benchmark detecting `generic/finance`, not `hpcl_finance`** (verified below). Executive-finance table-tokens (`profitability`, `ebitda`, `working_capital`, `cash_flow`, `pnl`, `management_accounts`, `fpa`) do not collide with any benchmark table.
- **`inventory_carrying_cost` is ceded to `supply_chain`** (which owns `carrying_cost`) rather than re-authored; the finance KPI slot it would have taken is filled by **Operating Profit (EBIT)**.

One shadow was found and fixed during authoring (see §4).

---

## 2. Coverage

| Metric | Value |
|---|---|
| Own concepts | **29** (25 measures + 4 dimensions) |
| Effective concepts (incl. inherited) | 43 |
| Aliases (total) | **235** (density 5.5 — deliberately tight, since the core base is reused not copied) |
| KPIs | **20** (full executive reasoning + data-quality per KPI) |
| Dimensions | 7 (4 own + 3 inherited) |
| Relationships | 35 (full operations → revenue → cost → margin → cash → investment → performance chain) |
| Business rules | 15 |
| Glossary terms | 18 |
| Synonyms (exact booster) | 12 |
| Business events | 10 |
| **Overall coverage** | **0.932** |

Extra advisory deliverables (loader-safe): **KPI Dependency Graph**, **Business Events**, **Future Data Mapping** (`data_mapping.json`, SAP FI/CO / S4HANA + Oracle Financials field names and CFO report names — P&L, CFO Pack, Cash Flow Statement, Segment P&L).

### KPI set (20)
Revenue Growth · Gross Margin *(reuses core)* · Operating Margin · EBITDA Margin · Net Profit Margin · Budget Variance *(reuses core)* · Financial Forecast Accuracy · Working Capital Days · Cash Conversion Cycle · Inventory Value · Operating Profit (EBIT) · Capex Utilization · Opex Efficiency · ROCE · ROI · EBITDA · Cash Flow · Operating Cost Ratio · Commercial Profitability · Financial Health Score.

---

## 3. Validation & Publishing

| Check | Result |
|---|---|
| Enterprise Validator — **errors** | **0** |
| Enterprise Validator — **warnings** | **0** |
| Published & gate-served | **yes** |
| Packs rejected | 0 |
| Business units after publish | **16** (was 15) |

Concept roles all fall inside the closed `ConceptRole` enum: `profit`, `margin`, `outcome`, `tenure`, `inventory`, `cost`, `performance`, `utilization`, `rating`, `category`, `status`.

---

## 4. Embedding Improvements, Novel-Synonym Benchmark & the one fix

**Novel-synonym probe: 62 finance surface forms** (SAP FI/CO, Oracle Financials, ERP, Excel/Power BI, CFO abbreviations):

| Metric | Value |
|---|---|
| Recall | **62 / 62 = 1.00** |
| Role accuracy | **1.00** |
| **False positives** | **0** (15 genuinely-foreign negatives, excluding core-owned finance terms which core correctly resolves) |

**The one warning, found and fixed:** the initial `net_profit` concept shadowed `core/finance.gross_profit`'s loose inherited alias `"net profit"` (core's `gross_profit` catch-alls `profit` / `net profit` / `earnings`). Since core cannot be modified, the concept was renamed **`net_profit_pat`** with surfaces `net_income` / `profit_after_tax` / `pat` / `npat` / `bottom_line`, dropping the colliding `net_profit` surface, and its five references updated. → **0 warnings.** (Honest note: a column literally named `net_profit` resolves to core `gross_profit` — a pre-existing core quirk this pack neither introduces nor can fix from a BU pack; it is documented as a core-module candidate in §8.)

---

## 5. Cross-Domain Benchmark — zero hijack, Finance benchmark protected

Every industry still detects **its own** domain, **byte-identical** to the pre-53J baseline — including the Finance benchmark, the acid test for this pack:

| Industry | Domain detected | Conf | Δ vs baseline |
|---|---|---|---|
| Retail | retail | 1.00 | unchanged |
| **Finance** | **finance** (generic/finance) | **1.00** | **unchanged (improvement 0)** |
| Manufacturing | manufacturing | 0.94 | unchanged |
| Logistics | logistics | 0.69 | unchanged |
| SaaS | saas | 0.74 | unchanged |
| Healthcare | healthcare | 0.80 | unchanged (improvement 0) |
| Insurance | insurance | 0.68 | unchanged (improvement 0) |
| Energy | hpcl_pipeline | 0.92 | unchanged |

- **`hpcl_finance` wins zero** benchmark industries; **no benchmark flip** on any industry.
- The **Finance benchmark stayed on `generic/finance`** because `hpcl_finance` deliberately does not resolve `closing_balance` / `gl_account` and carries no `ledger` table-token — so on the `ledger` table `generic/finance` still resolves more (and matches its table-token) and wins. This was the primary design risk of the phase and it was contained by construction, then measured.

**Positive detection (own domain):** a synthetic executive-finance schema (`ebitda, operating_margin, revenue_growth, cash_flow, roce, working_capital_days, capex, opex, net_profit_margin, financial_health_score` over tables `pnl / profitability / management_accounts`) → **`hpcl_finance`, confidence 1.0, 10/10 columns resolved.**

---

## 6. Regression Suite

**1190 passed / 3 failed** — identical to the standing baseline. Only the `test_ekl_evaluation_49` business-units assertion was updated `15 → 16`. All goldens byte-stable.

---

## 7. Honest Scope & Knowledge Gaps

- **No live finance dataset was loaded** — knowledge-layer readiness only; dashboard/deck/memo artifact quality is unmeasured for this domain.
- **NPV / IRR are glossary-documented, not standalone measures** (the brief's KPI list uses ROCE/ROI; NPV/IRR are captured under the `investment` dimension and `roi` glossary term). A full discounted-cash-flow measure set is a future extension.
- **`net_profit` literal column mis-resolves to core `gross_profit`** — a pre-existing core quirk, documented, not fixable from a BU pack (see §8).
- **Advisory deliverables are advisory** — business events / DQ rules / dependency graph are stored, not yet consumed by a runtime engine.

---

## 8. Cross-Domain Integration & Future Extensions (documented, **not** implemented)

Finance is the natural convergence point of the whole knowledge layer, so this pack sharpens the shared-module case that has been building since Phase 53F:

1. **Clean up `core/finance` `gross_profit` aliases.** Removing the loose `net profit` / `profit` catch-all aliases from core `gross_profit` would let `net_profit` resolve correctly and is a small, high-value core fix — deferred because it touches core and golden outputs.
2. **A `core/finance_exec` promotion.** The truly universal executive measures here (`operating_profit`/`ebitda`/`operating_margin`/`cash_flow`/`roce`) are candidates to sit in an extended core-finance module so every operating pack can express its results in the same financial vocabulary.
3. **Finance as the integration spine.** `business_unit` maps to every operating pack (retail/refinery/pipeline/LPG/aviation), `revenue`→ their throughput/sales measures, `opex`→ maintenance/energy/freight cost, `working_capital`→ supply-chain inventory and procurement payables. A future phase could author explicit cross-pack relationships (operational KPI → financial outcome) once a shared finance-exec core exists — this is the highest-value cross-domain integration in the whole layer.

All deferred by design — this is an authoring phase.

---

## 9. Files

`services/backend/knowledge/organizations/generic/hpcl_finance/` — `ontology.json`, `kpis.json`, `dimensions.json`, `relationships.json`, `business_rules.json`, `synonyms.json`, `narratives.json` (+ business_events + kpi_dependency_graph), `glossary.json`, `_meta.json`, `data_mapping.json` (advisory).

**11 HPCL packs now live:** retail, terminal, pipeline, refinery, lpg, aviation, asset_mgmt, supply_chain, procurement, esg_hse, **finance**. See `ENTERPRISE_KNOWLEDGE_MATURITY_REPORT.md` for the consolidated view.
