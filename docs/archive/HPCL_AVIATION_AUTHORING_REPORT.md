# HPCL Aviation Fuels — Enterprise Knowledge Pack (Phase 53E)

> A production knowledge pack for **airport aviation fuelling** — fuel farm, hydrant system,
> into-plane service, fuel quality, inventory, safety, dispatch and airline KPIs. **Knowledge
> only:** no runtime, EKL, Semantic-Parser, Governance, StoryPlan or Embedding-Provider change.

Date: 2026-07-03 · Pack: `generic/hpcl_aviation` v1.0.0 · Status: **approved, published, live-served**
· Model unchanged (`all-MiniLM-L6-v2`) · Thresholds unchanged.

---

## 1. What was authored

All 9 EKL files + 1 advisory doc under `knowledge/organizations/generic/hpcl_aviation/`:

| file | content |
|---|---|
| `ontology.json` | **30 own concepts** + 12 aviation table-tokens |
| `kpis.json` | **21 KPIs** each with the full executive-reasoning block (business/operational meaning, typical causes, business impact, executive decision, related KPIs, leading & lagging indicators, narrative trigger) **and data-quality rules** (expected units, expected range, impossible values, missing-value rule, anomaly rule) |
| `dimensions.json` | 12 dimensions with drill hierarchies (region▸airport▸fuel_farm▸tank; airline▸flight) |
| `relationships.json` | **19 links mapping the full fuelling lifecycle** receipt → storage → quality → hydrant → aircraft → flight → customer (doubling as the KPI dependency graph) |
| `business_rules.json` | 13 rules incl. the brief's polarity rules + density band, tank/pass-rate bounds, timestamp plausibility |
| `synonyms.json` | 11 exact synonyms incl. aviation finance vocabulary (into-plane revenue/cost) → inherited `revenue`/`cost` |
| `narratives.json` | subject/metric voice + 10 executive templates + **10 Business Events** (fuel contamination, ESD, aircraft delay, hydrant/bowser failure, fuel spill, quality failure, emergency refuelling, tank maintenance, compliance audit — each with trigger, severity, affected KPIs, expected narrative, recommended decisions) + an explicit **KPI dependency graph** |
| `glossary.json` | 17 terms (ATF/Jet A-1, into-plane, hydrant pit, FWS, MSEP, free water, density @15C, settling tank, OTR, tankering, apron/ramp, IATA/ICAO, ESD) |
| `data_mapping.json` | **Future Data Mapping** (advisory, not loaded): likely SQL / SAP / Oracle / Excel / Power BI / report field names per concept |
| `_meta.json` | v1.0.0, `ekl-1`, status approved |

**Concepts (30 own), each with IATA / airport / ATF / hydrant / SAP aliases (321 aliases, density
6.8):**
- **KPIs / measures (20):** fuel_uplift (throughput), fuel_receipt (quantity), refuelling_time
  (tenure), aircraft_turnaround (tenure), atf_inventory (inventory), tank_utilization (utilization),
  hydrant_availability (utilization), bowser_utilization (utilization), fuel_quality_pass_rate
  (outcome), water_contamination_rate (outcome), density_compliance (outcome), density (rating),
  on_time_refuelling (outcome), flight_delay_fuel (outcome), safety_incidents (outcome),
  emergency_shutdowns (outcome), maintenance_compliance (outcome), dispatch_accuracy (outcome),
  inventory_accuracy (outcome), fuel_loss (outcome).
- **Dimensions (10):** airport (location), fuel_farm, atf_tank, hydrant, refueller, aircraft,
  flight, airline, fuel_sample, filter_separator.

Every `concept_role` is a valid `ConceptRole` (the Compatibility-Bridge guardian). Where the enum
has no exact role, the closest honest fit is documented in each `meaning`.

## 2. Inheritance & reuse (never duplicate)

`inherits: ["core/time", "core/geography", "core/finance", "core/assets"]` — **core modules only**.
- **Reused `core/assets.asset_uptime`** for the **Equipment Availability** KPI; **`facility`** for
  the site — deliberately did **not** alias generic "plant"/"depot"/"station" (avoids shadow
  warnings and cross-domain collision).
- **Reused `core/finance`** `revenue`/`cost` via synonyms.
- **Authored aviation-distinct concepts** to satisfy "never duplicate retail/pipeline/refinery/LPG":
  `atf_tank`/`receipt_tank`/`issue_tank` (not refinery's `storage_tank`), `atf_inventory` (not
  refinery `inventory` / LPG `cylinder_inventory`), aviation-qualified reliability terms
  (`hydrant_esd`, `apron_safety_incidents`) instead of the pipeline/LPG generics.

Effective concept set = **47** (30 own + 17 inherited). Inheritance validated (no cycles, targets known).

## 3. Coverage

| metric | value |
|---|---|
| own / effective concepts | 30 / 47 |
| aliases (total / density) | **321 / 6.8** |
| KPIs (fully authored, with reasoning + DQ) | 21 |
| dimensions / relationships / rules / glossary | 12 / 19 / 13 / 17 |
| business events / KPI-dependency edges | 10 / 9+ |
| **overall coverage score** | **0.91** (highest of all packs) |
| unknown (referenced-but-undefined) concepts | 0 |

## 4. Validation

Deterministic validator over the composed pack: **0 errors, 0 warnings** — the strict success
criterion for this pack. Enforced and passed: valid `ConceptRole` for every concept; **unique
aliases across own concepts**; all references resolve; every KPI has a valid direction; `inherits`
targets exist with no cycle; `ekl-1` compatibility; approved. *(One authoring bug was caught and
fixed during validation: a relationship named a business event `leak_or_fire` as an endpoint —
relationship endpoints must be concept ids, so it was repointed to `safety_incidents`.)*

## 5. Approval & Publishing

`_meta.status = "approved"`. The gated runtime store loads the pack (**business units 10 → 11**,
`packs_rejected = 0`). The offline embedding index was rebuilt (`generic/hpcl_aviation`, 47
concepts, 384-d, **cached & fresh**). The live backend serves all **six** HPCL packs (`hpcl_aviation`,
`hpcl_lpg`, `hpcl_refinery`, `hpcl_pipeline`, `hpcl_retail`, `hpcl_terminal`).

## 6. Benchmark

### Domain Detection
- **Synthetic aviation schema** (fuel_uplift, refuelling_time, hydrant_availability,
  water_contamination_rate, on_time_refuelling, flight_delay_fuel, fuel_quality_pass_rate,
  atf_inventory, airline, hydrant; tables atf_uplift/into_plane_service) → **hpcl_aviation,
  confidence 1.0, 10/10 columns resolved.**
- **8-industry evaluation — no hijack.** Every industry keeps its own domain, **byte-identical to
  before this pack**: retail 1.0, finance 1.0, manufacturing 0.94, logistics 0.69, saas 0.74,
  healthcare 0.80 (imp 0), insurance 0.68 (imp 0), energy → hpcl_pipeline 0.92. **`hpcl_aviation`
  wins none of the generic benchmarks.** The domain-isolation discipline (aviation-only aliases; no
  generic `carrier`/`station`/`throughput`/`pressure`) held.

### Concept Resolution / Embedding Recall (novel-synonym benchmark)
51 novel aviation columns (IATA/airport/ATF/hydrant/SAP vocabulary), against the pack in isolation:

| metric | value |
|---|---|
| recall (resolved / probes) | **51 / 51 = 1.00** |
| role accuracy | **1.00** |
| **false positives** (10 negatives) | **0** |
| **cross-domain hijack** | **0** |

Examples: `atf_uplift`/`into_plane_volume`→Fuel Uplift, `hookup_time`→Refuelling Time,
`free_water`/`water_ppm`→Water Contamination, `hydrant_uptime`→Hydrant Availability,
`sample_pass_rate`→Fuel Quality Pass Rate, `hydrant_esd`→Emergency Shutdowns, `aerodrome`/`iata_code`
→Airport, `coalescer`→Filter Separator, `settling_tank`→ATF Tank. Negatives (`invoice_number`,
`parking_slot_no`, `cafeteria_menu_id`, …) all stayed OTHER.

### Alias Coverage
321 aliases across 30 concepts (density 6.8) — deliberately restrained (aviation-specific only) to
guarantee zero cross-domain hijack; IATA/ICAO codes, hydrant/into-plane vocabulary, ATF quality
terms (MSEP/FWS/free water/density@15C), SAP/Oracle field patterns.

### Regression
- **Full suite: 1190 passed, 3 failed** — the 3 are the documented pre-existing failures; **zero
  net-new failures.** The only test change was the dashboard business-unit count 10 → 11 (aviation
  vocabulary does not touch the acquisition DDL fixtures).
- **Goldens byte-stable:** all consistency / snapshot / rendered-output tests pass identically.

### Executive-narrative / decision / dashboard / presentation quality — honest status
The pack **supplies** everything these surfaces read for an aviation dataset: high-confidence domain
detection (1.0), 21 KPI concepts + directions, 10 executive narrative templates, **per-KPI executive
reasoning (causes, impact, decision, leading/lagging indicators, narrative trigger)**, and **10
business events with recommended decisions**. Executive-narrative and executive-decision *readiness*
are therefore materially improved and richer than earlier packs. I did **not** run an end-to-end
dashboard/deck/memo because **no real aviation dataset is loaded**, so I am not claiming measured
artifact quality — verified only at the knowledge layer (see gaps).

## 7. Knowledge Gaps & Future Extensions

- **No live aviation dataset** → end-to-end dashboard/deck/memo quality is unmeasured; knowledge is
  in place. Recommended next: load an into-plane / fuel-farm extract and run the full pipeline.
- **Business events / data-quality rules / KPI-dependency graph are advisory** (carried in
  `narratives.json` and `kpis.json`) — they are not yet consumed by a runtime event/anomaly engine;
  wiring them would be a separate (non-authoring) phase.
- **Quality parameters** beyond density/water (conductivity, MSEP, particulate, flash, freeze point)
  are glossary/sample-level; a structured fuel-spec sub-model is a future extension.
- **Tankering / supply optimisation** and **hydrant hydraulics** (pressure/flow) are intentionally
  out of scope to preserve domain isolation from the pipeline pack.
- **Shared `core/reliability` module** (availability/downtime/ESD/maintenance) would remove the
  reliability-vocabulary overlap now spread across pipeline/refinery/LPG/aviation — deferred.

## Success criteria — status
| Criterion | Status |
|---|---|
| Validates with zero errors and zero warnings | ✅ 0 / 0 |
| Publishes successfully | ✅ approved, gated store loads it (BUs 10→11), index built |
| Integrates into the EKL | ✅ inherits core, projects via ConceptRole bridge, live-served |
| Improves aviation terminology recognition | ✅ 51/51 novel-synonym recall; aviation schema → domain 1.0 |
| Maintains zero false positives | ✅ 0 FP on negatives; 0 cross-domain hijack |
| Zero regressions | ✅ 1190/3 byte-identical; goldens stable |
| Deterministic behavior | ✅ file-based, deterministic resolver + calibrated thresholds unchanged |
