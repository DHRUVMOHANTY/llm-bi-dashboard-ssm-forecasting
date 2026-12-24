# HPCL ESG / HSE / Sustainability — Enterprise Knowledge Authoring Report (Phase 53I)

**Pack:** `generic/hpcl_esg_hse` · **Version:** 1.0.0 · **Status:** approved → published → **LIVE**
**Date:** 2026-07-04 · **Type:** pure Enterprise Knowledge authoring (no runtime / EKL / parser / governance / StoryPlan / embedding-provider changes)

This pack teaches the platform **environmental, health, safety and sustainability** vocabulary — occupational safety (LTIFR/TRIR, near misses, permits, audits, training), process-safety incidents and CAPA, and the environmental / carbon agenda (Scope 1/2 emissions, carbon & energy intensity, water, waste, flaring, effluent, regulatory reporting). It is the 10th HPCL knowledge pack and is deliberately **domain-neutral**: it applies across Refinery, Pipeline, LPG, Aviation, Terminal, Supply Chain and Asset Management rather than to one operating unit.

---

## 1. Inheritance & Reuse (what was *not* re-authored)

Inherits **core modules only** — no peer pack is inherited:

`inherits: ["core/time", "core/geography", "core/finance", "core/assets"]`

Reused rather than duplicated:

| Reused concept | Source module | Used for |
|---|---|---|
| `facility` | core/assets | the site / plant / terminal where HSE-environmental performance is measured |
| `asset` | core/assets | the equipment tied to an incident or emission source |
| `cost`, `revenue` | core/finance | business-impact links (incidents drive cost; safety protects the licence to operate → revenue) |
| `region` | core/geography | site geography for water-stress / regional roll-up |
| `period`, `fiscal_year`, `quarter`, `month` | core/time | safety & environmental trend and disclosure calendar |

Only the four core modules that are actually used are inherited (no `core/people` / `core/products`), keeping the effective concept set tight and avoiding needless shadow surface.

**Domain isolation — what ESG/HSE cedes.** ESG/HSE vocabulary brushes against several packs; the pack was authored to stay disjoint:
- **Asset Management** — `asset_mgmt` owns `inspection_compliance`, `monitoring_type`, `failure_mode`. This pack's assurance concept is authored as **`audit_compliance` / `audit` (HSE audit)** and it does **not** reuse the `inspection_compliance` aliases; asset-integrity inspection stays in the asset pack, HSE audit lives here.
- **Refinery / Pipeline** — those packs own `specific_energy_consumption` / `energy_consumption`. This pack authors **`energy_intensity`** (efficiency-normalised) and **carbon** measures, and deliberately avoids the bare energy-consumption aliases.
- **Finance** — emissions and incidents **roll up into** core `cost`/`revenue` for business impact; no bare `cost`/`spend`/`revenue` aliases are authored.

---

## 2. Coverage

| Metric | Value |
|---|---|
| Own concepts | **33** (21 measures + 12 dimensions) |
| Effective concepts (incl. inherited) | 50 |
| Aliases (total) | **312** (density 6.2 — precise, not padded) |
| KPIs | **20** (full executive reasoning + data-quality per KPI) |
| Dimensions | 15 (12 own + 3 inherited) |
| Relationships | 35 (full HSE lifecycle + environmental chains) |
| Business rules | 16 |
| Glossary terms | 18 |
| Synonyms (exact booster) | 12 |
| Business events | 10 |
| **Overall coverage** | **0.939** (highest of the HPCL packs) |

Extra advisory deliverables (loader-safe, not consumed by the runtime): **KPI Dependency Graph**, **Business Events** (in `narratives.json`), and **Future Data Mapping** (`data_mapping.json`, SAP EHS/EHSM + Oracle EHS field names and regulatory report names — GHG Inventory, BRSR/GRI, etc.).

### KPI set (20)
LTIFR · TRIR · Near Miss Rate · Safety Observation Rate · Incident Frequency · Permit Compliance · Audit Compliance · Training Compliance · Corrective Action Closure · Safety Compliance Score · Carbon Emissions · Carbon Intensity · Scope 1 Emissions · Scope 2 Emissions · Water Consumption · Energy Intensity · Waste Generated · Waste Recycled · Flaring Volume · Environmental Incidents.

### Lifecycle modelled (relationships)
Safety: `hazard → risk_assessment → incident → corrective_action → corrective_action_closure → safety_compliance_score → revenue`, with leading indicators (`near_miss_rate`, `safety_observation_rate`, `training_compliance`, `permit_to_work`) **reducing** incidents and `incident → cost`. Environmental: `emission_source → scope1/scope2 → carbon_emissions → carbon_intensity / cost`, `flaring_volume → scope1`, `energy_intensity → scope2`, and the water/waste chains. Acyclic (no relationship-cycle warnings).

---

## 3. Validation & Publishing

| Check | Result |
|---|---|
| Enterprise Validator — **errors** | **0** |
| Enterprise Validator — **warnings** | **0** |
| Approval (`_meta.status`) | approved |
| Published & gate-served | **yes** |
| Packs rejected | 0 |
| Business units after publish | **15** (was 14) |

Concept roles all fall inside the closed `ConceptRole` enum: `outcome`, `rating`, `category`, `status`.

---

## 4. Embedding Improvements & Novel-Synonym Benchmark

**Novel-synonym probe: 68 ESG/HSE surface forms** never written as-is but expected to resolve (SAP EHS/EHSM, Oracle EHS, ISO 14001/45001, OSHA, GHG-Protocol, regulatory, Excel/Power BI):

| Metric | Value |
|---|---|
| Recall | **68 / 68 = 1.00** |
| Role accuracy | **1.00** |
| Method | 68 exact/alias |
| **False positives** | **0** (15 genuinely-foreign negatives: office/badge/printer/locker/cafeteria/parking/uuid + cross-domain healthcare/insurance/retail/SaaS terms) |

Clean on the first pass — no collisions to fix.

---

## 5. Cross-Domain Benchmark — zero hijack

Every industry still detects **its own** domain, **byte-identical** to the pre-53I baseline:

| Industry | Domain detected | Conf | Δ vs baseline |
|---|---|---|---|
| Retail | retail | 1.00 | unchanged |
| Finance | finance | 1.00 | unchanged |
| Manufacturing | manufacturing | 0.94 | unchanged |
| Logistics | logistics | 0.69 | unchanged |
| SaaS | saas | 0.74 | unchanged |
| Healthcare | healthcare | 0.80 | unchanged (improvement 0) |
| Insurance | insurance | 0.68 | unchanged (improvement 0) |
| Energy | hpcl_pipeline | 0.92 | unchanged |

- **`hpcl_esg_hse` wins zero** benchmark industries; **no HPCL pack flip** on any non-energy industry.
- ESG/HSE has **no benchmark among the eight**, and none of its vocabulary (LTIFR, emissions, carbon, flaring, permit, incident, audit, waste) appears in any benchmark schema — hijack risk was structurally low, and the energy benchmark in particular was protected by keeping `energy_intensity`/carbon disjoint from the refinery/pipeline energy-consumption measures. Measured and confirmed.

**Positive detection (own domain):** a synthetic HSE/sustainability schema (`ltifr, trir, near_miss_rate, permit_compliance, carbon_emissions, scope1_emissions, water_consumption, flaring_volume, incident, waste_recycled` over tables `hse_incidents / emissions / sustainability`) → **`hpcl_esg_hse`, confidence 1.0, 10/10 columns resolved.**

---

## 6. Regression Suite

**1190 passed / 3 failed** — identical to the standing baseline (the 3 failures are the pre-existing, unrelated ones). Only the `test_ekl_evaluation_49` business-units assertion was updated `14 → 15`. All goldens byte-stable.

---

## 7. Honest Scope & Knowledge Gaps

- **No live ESG/HSE dataset was loaded.** These results measure **knowledge-layer readiness** — validation, publishing, terminology recognition, domain detection and isolation. Dashboard / deck / memo **artifact quality is unmeasured** for this domain until a real dataset is connected.
- **Advisory deliverables are advisory.** Business events, data-quality rules and the KPI dependency graph are authored and stored but are **not yet consumed by a runtime engine**.
- **Polarity nuance is documented, not enforced at runtime.** Near-miss / observation rates are modelled `higher_is_better` with an explicit business rule that a *falling* reporting rate can mean weaker reporting rather than a safer operation — a genuine ESG interpretation trap that the narrative layer should respect when it consumes this pack.
- **Scope 3 is glossary-documented, not a KPI.** The pack authors Scope 1 and Scope 2 as measures (per the brief's KPI list) and documents Scope 3 (value-chain) in the glossary; a full Scope 3 measure with its own drivers is a future extension.

---

## 8. Cross-Domain Integration & Future Extensions (documented, **not** implemented)

ESG/HSE is the most horizontally-shared of all the packs — it is *meant* to overlay every operating unit — which makes it the strongest case yet for the shared-module opportunities noted since Phase 53F, all deferred because they touch `core/` and/or goldens:

1. **A `core/hse_safety` shared module.** Because this pack is domain-neutral by design, its safety spine (`incident`, `incident_type`, `corrective_action`, `permit_to_work`, `ltifr`/`trir`) is the natural candidate to promote into core so every operating pack (refinery/pipeline/LPG/aviation/terminal/asset_mgmt) can reference one incident/CAPA definition instead of each re-authoring safety concepts — the same pattern `core/assets.asset_uptime` already proves.
2. **ESG as a cross-pack overlay.** `emission_source` and `energy_intensity` connect to refinery/pipeline energy and throughput; `incident` connects to asset_mgmt `failure_mode` and `emergency_repairs`; `contractor` connects to procurement `vendor`. A future phase could author explicit cross-pack relationships once a shared safety/energy core exists.
3. **Scope 3 & regulatory disclosure engine.** A full value-chain Scope 3 measure and a mapping from `regulatory_report` to disclosure frameworks (BRSR / GRI / TCFD) is a documented but unbuilt extension.

All are **deferred by design** — this is an authoring phase.

---

## 9. Files

`services/backend/knowledge/organizations/generic/hpcl_esg_hse/` — `ontology.json`, `kpis.json`, `dimensions.json`, `relationships.json`, `business_rules.json`, `synonyms.json`, `narratives.json` (+ business_events + kpi_dependency_graph), `glossary.json`, `_meta.json`, `data_mapping.json` (advisory).

**10 HPCL packs now live:** retail, terminal, pipeline, refinery, lpg, aviation, asset_mgmt, supply_chain, procurement, **esg_hse**.
