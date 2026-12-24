# Enterprise Knowledge Maturity Report — HPCL Knowledge Layer

**Baseline as of:** 2026-07-04 (end of Phase 53J) · **Scope:** all published HPCL Enterprise Knowledge packs
**Purpose:** the consolidated baseline before **Phase 54**. Consolidates every pack authored in Phases 52–53J: coverage, KPIs, aliases, embedding performance, validation status, cross-domain benchmark results, remaining gaps, and recommended future core-module candidates.

> **Honest framing (applies throughout):** these are **knowledge-layer readiness** measurements — validation, publishing, terminology recognition, domain detection, cross-domain isolation and embedding recall. **No live HPCL datasets have been loaded**, so dashboard / deck / memo **artifact quality is unmeasured**. Every number below is deterministic and reproducible from the shipped knowledge files; no AI was used to compute them.

---

## 1. Portfolio at a glance

| | Value |
|---|---|
| HPCL knowledge packs (live) | **11** |
| Total business units in the served store | **16** (11 HPCL + 5 generic reference: finance, logistics, manufacturing, retail, saas) |
| Own concepts (HPCL) | **290** |
| Effective concepts incl. inherited (HPCL) | **486** |
| Aliases (HPCL) | **3,390** |
| KPIs (HPCL) | **202** |
| Dimensions (HPCL) | **110** |
| Relationships (HPCL) | **249** |
| Business rules (HPCL) | **135** |
| Glossary terms (HPCL) | **195** |
| Synonyms (HPCL) | **154** |
| Business-event definitions | ~100 (10 per operational pack) |
| **Validation errors / warnings (all packs)** | **0 / 0** |
| Packs rejected by the gate | **0** |
| Average pack coverage | **0.908** |
| Regression suite | **1190 passed / 3 pre-existing failures** (byte-identical across all 12 phases) |

---

## 2. Per-pack summary

| Pack | Phase | Own | Aliases | KPIs | Dims | Rels | Coverage | Err/Warn |
|---|---|---|---|---|---|---|---|---|
| generic/hpcl_retail | 52 / 53A | 13 | 272 | 12 | 5 | 10 | 0.873 | 0 / 0 |
| generic/hpcl_terminal | 52 / 53A | 14 | 276 | 10 | 5 | 10 | 0.880 | 0 / 0 |
| generic/hpcl_pipeline | 53B-1 | 21 | 312 | 14 | 8 | 13 | 0.883 | 0 / 0 |
| generic/hpcl_refinery | 53C | 27 | 351 | 23 | 8 | 17 | 0.903 | 0 / 0 |
| generic/hpcl_lpg | 53D | 30 | 352 | 21 | 10 | 18 | 0.901 | 0 / 0 |
| generic/hpcl_aviation | 53E | 30 | 321 | 21 | 12 | 19 | 0.908 | 0 / 0 |
| generic/hpcl_asset_mgmt | 53F | 27 | 280 | 21 | 12 | 19 | 0.924 | 0 / 0 |
| generic/hpcl_supply_chain | 53G | 33 | 359 | 20 | 12 | 36 | 0.907 | 0 / 0 |
| generic/hpcl_procurement | 53H | 33 | 320 | 20 | 16 | 37 | 0.935 | 0 / 0 |
| generic/hpcl_esg_hse | 53I | 33 | 312 | 20 | 15 | 35 | 0.939 | 0 / 0 |
| generic/hpcl_finance | 53J | 29 | 235 | 20 | 7 | 35 | 0.932 | 0 / 0 |
| **Total** | | **290** | **3,390** | **202** | **110** | **249** | **0.908 avg** | **0 / 0** |

Highest coverage: **esg_hse (0.939)**, procurement (0.935), finance (0.932), asset_mgmt (0.924). The two Phase-52 packs (retail, terminal) are the lowest because they were authored first and lean more on inherited concepts; they were enriched in 53A (aliases roughly doubled, recall → 1.0).

---

## 3. Validation & publishing status

- **Every pack: 0 validator errors, 0 warnings.** All 11 are `status: approved`, gate-served, and appear in the live served store (`org="generic"`, the org the live pipeline queries).
- **Compatibility Bridge intact** — every concept role is inside the closed `ConceptRole` enum, so downstream governance / StoryPlan / narrative code is untouched.
- **Inheritance discipline** — every pack inherits `core/` modules only (never a peer pack), reusing `core/finance`, `core/assets`, `core/geography`, `core/time`, and (where used) `core/people` / `core/products`.

---

## 4. Embedding performance (novel-synonym recall)

Each pack was benchmarked with a set of **novel** surface forms (never written verbatim as aliases) drawn from the relevant ERP/standards vocabularies (SAP MM/PM/EHS/FI/CO/Ariba/SRM/WM/EWM, Oracle EAM/SCM/Procurement/EHS/Financials, ISO 14001/45001, OSHA, GHG Protocol, Excel/Power BI). Retrieval = offline alias-level max-pool index over `sentence-transformers/all-MiniLM-L6-v2` (384-d), precision-first.

| Pack | Novel probes | Recall | Role acc. | False positives |
|---|---|---|---|---|
| pipeline | 47 | 1.00 | — | 0 |
| refinery | 48 | 1.00 | — | 0 |
| lpg | 51 | 1.00 | — | 0 |
| aviation | 51 | 1.00 | — | 0 |
| asset_mgmt | 52 | 1.00 | 1.00 | 0 |
| supply_chain | 67 | 1.00 | 1.00 | 0 |
| procurement | 74 | 1.00 | 1.00 | 0 |
| esg_hse | 68 | 1.00 | 1.00 | 0 |
| finance | 62 | 1.00 | 1.00 | 0 |

**Recall 1.0 with 0 false positives across every pack.** The embedding recall lever is `concept.name + aliases` (embedded) plus `synonyms` (exact); `meaning`/`glossary`/`kpis` do not feed resolution. Two FP classes were caught and eliminated during authoring: an own-concept embedding collision (supply_chain `shipment`→`shipped_volume`, fixed by renaming to "Outbound Consignment") and a mis-designed negative set that tested inherited-core resolution (procurement / finance — corrected to genuinely-foreign negatives).

---

## 5. Cross-domain benchmark — zero hijack, sustained across all 11 packs

The 8-industry benchmark (Retail, Finance, Manufacturing, Logistics, Healthcare, Insurance, SaaS, Energy) was re-run after **every** pack. Result, unchanged from before Phase 52 and identical after Phase 53J:

| Industry | Detected domain | Conf | Improvement |
|---|---|---|---|
| Retail | retail | 1.00 | 2 (footfall, sell_through) |
| Finance | finance | 1.00 | 0 |
| Manufacturing | manufacturing | 0.94 | 3 (downtime, scrap, yield) |
| Logistics | logistics | 0.69 | 2 (pipeline_loss, transit_days) |
| SaaS | saas | 0.74 | 2 (active_subscriptions, churn) |
| Healthcare | healthcare | 0.80 | 0 |
| Insurance | insurance | 0.68 | 0 |
| Energy | **hpcl_pipeline** | 0.92 | 1 (line_loss) |

- **No HPCL pack won any of the 8 benchmark industries** (the Energy → `hpcl_pipeline` detection is correct coverage — a real pipeline schema — not a hijack; it predates and is unaffected by the later packs).
- Each new pack was validated against **its own synthetic domain schema** and detected at **confidence 1.0** with all probe columns resolved. The highest-risk packs were contained by construction and then measured:
  - **asset_mgmt** (reliability overlaps every operational pack) — manufacturing stayed 0.94.
  - **supply_chain** (is essentially logistics' territory) — ceded carrier/route/transit/throughput to `logistics`; logistics stayed logistics 0.69.
  - **finance** (overlaps every domain, and the Finance benchmark exists) — reused `core/finance`, avoided `account_balance`/`ledger_account` and ledger/gl table-tokens; the Finance benchmark stayed on `generic/finance`.

**The consistent isolation method:** author domain-specific aliases and table-tokens; cede shared primitives to the pack/core that owns them (exact-match 1.0 is unbeatable); avoid benchmark-colliding exact terms; then *measure* all 8 industries plus a synthetic domain schema every phase.

---

## 6. Remaining knowledge gaps

1. **No live datasets** — artifact quality (dashboards / decks / memos) is unproven for any HPCL domain. This is the single biggest gap and the natural focus for Phase 54.
2. **Advisory deliverables are not consumed by the runtime** — business events, data-quality rules and KPI dependency graphs are authored and stored (loader-safe) but no engine reads them yet. Wiring an anomaly/narrative engine to them is unbuilt.
3. **Cross-pack relationships are within-pack only** — each pack models its own lifecycle; there are no authored edges *between* packs (e.g. terminal throughput → supply-chain movement → finance revenue). These are documented per pack but require shared-core infrastructure to implement cleanly.
4. **Duplicated shared concepts across operational packs** — reliability (MTBF/MTTR/downtime/availability), safety (incident/CAPA/permit) and transport (carrier/route/shipment) are each re-expressed in multiple packs. Functionally correct, but not DRY.
5. **A core-data quirk** — `core/finance.gross_profit` carries loose `net profit` / `profit` aliases, so a literal `net_profit` column mis-resolves to gross_profit. Small, high-value core fix, deferred.
6. **NPV/IRR and full DCF** are glossary-level in finance, not measures.

---

## 7. Recommended future core-module candidates (documented, not built)

These have been flagged incrementally since Phase 53F and are the recommended DRY refactors for a **separately-reviewed infrastructure phase** (each touches `core/` and/or golden outputs, so none belongs in an authoring phase):

| Candidate core module | Promote from | Consumed by | Value |
|---|---|---|---|
| **core/reliability** | asset_mgmt (MTBF/MTTR/downtime/failure/availability, maintenance/inspection compliance) | pipeline, refinery, lpg, aviation, terminal | eliminate repeated reliability concepts; `core/assets.asset_uptime` already proves the pattern |
| **core/hse_safety** | esg_hse (incident/incident_type/CAPA/permit_to_work/LTIFR/TRIR) | every operating pack | one incident/CAPA definition for all units; esg_hse is domain-neutral by design |
| **core/logistics_transport** | logistics + supply_chain (carrier/route/transit_time/throughput/shipment/vehicle) | pipeline, terminal, lpg, aviation, supply_chain | ends the "cede to logistics" workaround; lets transport and distribution be owned separately without duplication |
| **core/sourcing_commerce** | procurement (vendor/PO/invoice/payment_terms/contract) + sales-order side | procurement, supply_chain, order-management | one counterparty/document model; stops `vendor`↔`carrier` ad-hoc overlap |
| **core/finance_exec** | finance (operating_profit/ebitda/operating_margin/cash_flow/roce) | every operating pack | lets each pack express results in one financial vocabulary; enables operational-KPI → financial-outcome edges |
| **core/finance cleanup** | fix `gross_profit` loose aliases | all | small correctness fix so `net_profit` resolves properly |

**Highest-value first:** `core/finance_exec` + explicit cross-pack operational→financial relationships is the single most valuable integration in the layer (it makes the whole "operations → business outcome" story real), followed by `core/hse_safety` and `core/reliability` as the broadest de-duplication wins.

---

## 8. What is proven vs. what is next (Phase 54 entry criteria)

**Proven now:** 11 production knowledge packs covering HPCL's downstream value chain (retail, terminal, pipeline, refinery, LPG, aviation) plus the cross-cutting functions (asset management, supply chain, procurement, ESG/HSE, finance); 290 concepts / 3,390 aliases / 202 KPIs; validation clean; embedding recall 1.0 at 0 false positives; zero cross-domain hijack; zero regressions across twelve consecutive phases; deterministic and reproducible.

**Recommended for Phase 54:** (a) connect at least one **live HPCL-shaped dataset** per domain and measure real dashboard/deck/memo quality against this knowledge; (b) begin the **shared-core refactor** starting with `core/finance_exec` + cross-pack operational→financial relationships; (c) wire the **advisory deliverables** (business events / DQ rules / dependency graphs) into a runtime anomaly-and-narrative engine.

---

*Generated deterministically from the shipped knowledge files and the Phase-49 evaluation framework (`coverage_for`, `validate_pack`, `run_all_benchmarks`). Individual authoring reports: `HPCL_PIPELINE_/REFINERY_/LPG_/AVIATION_/ASSET_MANAGEMENT_/SUPPLY_CHAIN_/PROCUREMENT_/ESG_HSE_/FINANCE_AUTHORING_REPORT.md` and `PHASE_53A_KNOWLEDGE_ENRICHMENT_REPORT.md`.*
