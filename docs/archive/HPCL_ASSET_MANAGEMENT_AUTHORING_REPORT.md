# HPCL Asset Management & Reliability — Enterprise Knowledge Pack (Phase 53F)

> A production knowledge pack for **enterprise asset management & reliability engineering** —
> maintenance, inspections, work orders, condition monitoring, failures and reliability KPIs. The
> **cross-cutting** pack every operational HPCL unit's data can be read through. **Knowledge only:**
> no runtime / EKL / Semantic-Parser / Governance / StoryPlan / Embedding-Provider change, and
> **no core-module change** (the brief's explicit constraint).

Date: 2026-07-03 · Pack: `generic/hpcl_asset_mgmt` v1.0.0 · Status: **approved, published, live-served**
· Model unchanged (`all-MiniLM-L6-v2`) · Thresholds unchanged.

---

## 1. What was authored

All 9 EKL files + 1 advisory doc under `knowledge/organizations/generic/hpcl_asset_mgmt/`:

| file | content |
|---|---|
| `ontology.json` | **27 own concepts** + 12 reliability table-tokens |
| `kpis.json` | **21 KPIs** each with full executive reasoning (business/operational meaning, typical causes, business impact, executive decision, leading & lagging indicators, related KPIs, narrative trigger) **and data-quality rules** (expected units/range, impossible values, missing-value rule, anomaly rule) |
| `dimensions.json` | 12 dimensions (reusing inherited `asset`; asset_category / criticality / failure_mode / maintenance_type / monitoring_type / crew / spare_part / warehouse) |
| `relationships.json` | **19 links modelling the full asset lifecycle** asset → inspection → condition → maintenance → availability → reliability → production → business KPI (also the KPI dependency graph) |
| `business_rules.json` | 14 rules incl. the brief's polarity rules + MTTR≤MTBF, availability bound, downtime≤calendar, plausibility |
| `synonyms.json` | 9 exact synonyms → own concepts and inherited `cost` |
| `narratives.json` | subject/metric voice + 9 executive templates + **10 Business Events** (equipment failure, unexpected shutdown, PM, predictive alert, calibration/inspection failure, critical alarm, emergency repair, spares shortage, maintenance delay — each with trigger, severity, affected KPIs, expected narrative, recommended decisions) + explicit **KPI dependency graph** |
| `glossary.json` | 17 terms (MTBF, MTTR, availability, RUL, PM/PdM/CM, work order, condition monitoring, FMEA/RCA, bad actor, criticality, backlog, MRO, MTTA, reactive ratio) |
| `data_mapping.json` | **Future Data Mapping** (advisory, not loaded): likely SQL / SAP PM / IBM Maximo / Oracle EAM / Excel / Power BI / report field names per concept |
| `_meta.json` | v1.0.0, `ekl-1`, status approved |

**Concepts (27 own), each with maintenance / reliability / CMMS / EAM aliases (280 aliases, density
6.4 — deliberately precise):**
- **KPIs / measures (18):** mtbf (tenure), mttr (tenure), asset_health_score (rating), failure_rate
  (outcome), maintenance_cost (cost), maintenance_backlog (outcome), pm_compliance (outcome),
  pdm_accuracy (outcome), inspection_compliance (outcome), schedule_compliance (outcome), downtime
  (tenure), wo_completion_rate (outcome), emergency_repairs (outcome), repeat_failures (outcome),
  spares_availability (outcome), maintenance_response_time (tenure), asset_utilization (utilization),
  rul (tenure). Availability / Equipment Availability KPIs reuse inherited `asset_uptime`.
- **Dimensions (9):** asset_category, work_order, maintenance_type, failure_mode, criticality,
  monitoring_type, maintenance_crew, spare_part, warehouse.

## 2. Inheritance & reuse (never duplicate)

`inherits: ["core/time", "core/geography", "core/finance", "core/assets"]` — **core modules only;
no core module created or modified** (brief constraint honoured).
- **Reused `core/assets.asset`** as the individual asset/equipment entity (not re-authored) — the
  `asset_category` dimension classifies it; equipment *types* (pump/motor/compressor/valve/exchanger/
  furnace/boiler/reactor/column) are documented in the glossary and data-mapping rather than
  authored as hijack-prone aliases.
- **Reused `core/assets.asset_uptime`** for the Availability / Equipment Availability KPIs (no
  duplicate availability concept); **`facility`** for the site.
- **Reused `core/finance`** `cost` via synonyms.
- **Authored only reliability-specific concepts.** MTBF/MTTR/downtime/inspection_compliance overlap
  the operational packs at the alias level (unavoidable — see §8), but this is the *canonical*
  reliability home for them.

Effective concept set = **44** (27 own + 17 inherited). Inheritance validated (no cycles, targets known).

## 3. Coverage

| metric | value |
|---|---|
| own / effective concepts | 27 / 44 |
| aliases (total / density) | **280 / 6.4** (precise, not padded) |
| KPIs (with reasoning + DQ) | 21 |
| dimensions / relationships / rules / glossary | 12 / 19 / 14 / 17 |
| business events / KPI-dependency edges | 10 / 9+ |
| **overall coverage score** | **0.92** (highest of all packs) |
| unknown (referenced-but-undefined) concepts | 0 |

## 4. Validation

Deterministic validator over the composed pack: **0 errors, 0 warnings** — the strict success
criterion met. Enforced and passed: valid `ConceptRole` for every concept; unique aliases across own
concepts; all references resolve (incl. relationships to inherited `asset` / `asset_uptime` /
`revenue`); every KPI has a valid direction; no inheritance cycle; `ekl-1`; approved.

## 5. Approval & Publishing

`_meta.status = "approved"`. The gated runtime store loads the pack (**business units 11 → 12**,
`packs_rejected = 0`). The offline embedding index was rebuilt (`generic/hpcl_asset_mgmt`, 44
concepts, 384-d, **cached & fresh**). The live backend serves all **seven** HPCL packs.

## 6. Benchmark

### Domain Detection
- **Synthetic maintenance schema** (mtbf, mttr, failure_rate, maintenance_backlog, pm_compliance,
  asset_health_score, work_order, failure_mode, spares_availability, criticality; tables
  work_orders/asset_reliability/cmms) → **hpcl_asset_mgmt, confidence 1.0, 10/10 columns resolved.**
- **8-industry evaluation — no hijack.** Every industry keeps its own domain, **byte-identical to
  before this pack**: retail 1.0, finance 1.0, manufacturing 0.94, logistics 0.69, saas 0.74,
  healthcare 0.80 (imp 0), insurance 0.68 (imp 0), energy → hpcl_pipeline 0.92. **`hpcl_asset_mgmt`
  wins none of them, and no benchmark flipped.** This was the highest hijack risk of any pack
  (reliability vocabulary — downtime, availability, failure — overlaps Manufacturing and every
  operational pack), and it was contained by keeping aliases CMMS/EAM-precise (no `downtime_hours`/
  `oee`/`machine`/`plant`) and table-tokens reliability-only.

### Concept Resolution / Embedding Recall (novel-synonym benchmark)
52 novel maintenance/reliability columns (CMMS/SAP-PM/Maximo/Oracle-EAM vocabulary), against the pack:

| metric | value |
|---|---|
| recall (resolved / probes) | **52 / 52 = 1.00** |
| role accuracy | **1.00** |
| **false positives** (10 negatives) | **0** |
| **cross-domain hijack** | **0** |

Examples: `mean_time_between_failures`→MTBF, `mean_time_to_repair`→MTTR, `breakdown_rate`→Failure
Rate, `overdue_work_orders`→Maintenance Backlog, `pdm_hit_rate`→Predictive Accuracy,
`bad_actors`→Repeat Failures, `spares_fill_rate`→Spare Parts Availability, `object_type`→Asset
Category, `damage_mechanism`→Failure Mode, `vibration_monitoring`→Condition Monitoring Type.
Negatives (`invoice_number`, `parking_slot_no`, `cafeteria_menu_id`, …) all stayed OTHER.

### Alias Coverage
280 aliases across 27 concepts (density 6.4) — deliberately restrained and reliability-precise; CMMS/
EAM abbreviations (MTBF/MTTR/MTTA/RUL/PM/PdM/CM/MRO/FMEA/RCA), work-order and condition-monitoring
vocabulary. Equipment-type values are documentation, not aliases, to guarantee zero hijack.

### Regression
- **Full suite: 1190 passed, 3 failed** — the 3 are the documented pre-existing failures; **zero
  net-new failures.** The only test change was the dashboard business-unit count 11 → 12 (reliability
  vocabulary does not touch the acquisition DDL fixtures).
- **Goldens byte-stable:** all consistency / snapshot / rendered-output tests pass identically.

### Executive-narrative / decision quality — honest status
The pack supplies domain detection (1.0), 21 KPI concepts + directions, 9 narrative templates,
**per-KPI executive reasoning**, and **10 business events with recommended decisions** — materially
improving executive-narrative and executive-decision readiness for maintenance/reliability data. As
with 53B–E, **no live reliability dataset is loaded**, so end-to-end dashboard/deck/memo quality is
not measured — verified only at the knowledge layer.

## 7. Knowledge Gaps & Future Extensions

- **No live CMMS/EAM dataset** → end-to-end artifact quality unmeasured; knowledge is in place.
- **Business events / DQ rules / KPI-dependency graph are advisory** (in `narratives.json` /
  `kpis.json`); not yet consumed by a runtime event/anomaly engine — wiring is a separate phase.
- **Weibull / reliability-growth modelling** (beta/eta, hazard curves) and **RCM/criticality
  scoring** are glossary-level; a quantitative reliability sub-model is a future extension.
- **Equipment-type taxonomy** is a classification dimension + documentation; a structured
  equipment-class hierarchy (ISO 14224 taxonomy) could be authored if datasets need it.

## 8. Cross-Domain Reuse Opportunities (documented, NOT implemented)

This pack makes concrete the reliability-vocabulary overlap flagged across Phases 53B–E. Peer packs
cannot inherit each other, so **each operational pack today carries its own copy** of reliability
concepts:

| concept | pipeline | refinery | LPG | aviation | asset_mgmt (this) |
|---|---|---|---|---|---|
| MTBF / MTTR | repair_time | mtbf, mttr | — | — | **mtbf, mttr (canonical)** |
| downtime | pipeline_downtime | unit_downtime | plant_downtime | (via asset_uptime) | **downtime (canonical)** |
| availability | (asset_uptime) | (asset_uptime) | (asset_uptime) | (asset_uptime) | (asset_uptime) |
| maintenance_compliance | — | — | maintenance_compliance | maintenance_compliance | pm_/inspection_/schedule_compliance |
| emergency_shutdowns | ✓ | — | ✓ | ✓ | (emergency_repairs — distinct) |
| inspection_compliance | ✓ | — | — | — | **inspection_compliance (canonical)** |

**Recommended future shared module — `core/reliability`** (infrastructure change, deliberately NOT
done here per the brief): promote `mtbf`, `mttr`, `downtime`, `maintenance_compliance`,
`inspection_compliance`, `failure_rate`, `emergency_shutdowns` into a new core module. Then every
operational pack (`pipeline`, `refinery`, `lpg`, `aviation`) would add `"core/reliability"` to its
`inherits` and **delete its local copies**, removing the duplication with a one-line change per pack
and zero downstream impact (the loader already flattens core inheritance). `asset_uptime` already
demonstrates the pattern (it lives in `core/assets` and all packs reuse it). This is the single
highest-value DRY refactor in the knowledge base — but it touches shared core infrastructure and the
goldens, so it belongs in a dedicated, separately-reviewed phase, not an authoring phase.

## Success criteria — status
| Criterion | Status |
|---|---|
| Validates with zero errors and zero warnings | ✅ 0 / 0 |
| Publishes successfully | ✅ approved, gated store loads it (BUs 11→12), index built |
| Integrates into the EKL | ✅ inherits core only, projects via ConceptRole bridge, live-served |
| Improves maintenance / reliability terminology recognition | ✅ 52/52 novel-synonym recall; maintenance schema → domain 1.0 |
| Maintains zero false positives | ✅ 0 FP; 0 cross-domain hijack (highest-risk pack) |
| Zero regressions | ✅ 1190/3 byte-identical; goldens stable |
| Deterministic behavior | ✅ file-based, deterministic resolver + calibrated thresholds unchanged |
| No architecture refactor / no core-module change | ✅ authoring only; core/reliability documented, not built |
