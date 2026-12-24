# HPCL Refinery Operations — Enterprise Knowledge Pack (Phase 53C)

> The **flagship** operational knowledge pack: teaches the platform to understand refinery datasets
> — crude, process units, yields, refining margin, energy, reliability, quality and turnarounds —
> before the structural pipeline runs. **Knowledge only:** no runtime, EKL, Semantic-Parser,
> Governance, StoryPlan, Embedding-Provider or Narrative-Authority change.

Date: 2026-07-03 · Pack: `generic/hpcl_refinery` v1.0.0 · Status: **approved, published, live-served**
· Model unchanged (`all-MiniLM-L6-v2`) · Thresholds unchanged.

---

## 1. What was authored

All 9 pack files under `knowledge/organizations/generic/hpcl_refinery/` — the largest HPCL pack:

| file | content |
|---|---|
| `ontology.json` | **27 own concepts** + 13 refinery table-tokens |
| `kpis.json` | **23 KPIs** (the brief's full list) each with business/executive/operational meaning, formula, thresholds, related KPIs, business questions, executive decisions, narrative template |
| `dimensions.json` | 8 dimensions with drill hierarchies (region▸facility▸process_unit▸equipment; facility▸tank) |
| `relationships.json` | **17 links mapping the full refinery flow** feedstock → process units → intermediate yields → finished products → margin/revenue, plus energy→cost and reliability→availability |
| `business_rules.json` | 12 rules incl. the brief's polarity rules (yield↑, energy↓, downtime↓, utilization↑, sulfur↓, recovery↑; turnaround reduces utilization; shutdown reduces throughput) + bounds/plausibility |
| `synonyms.json` | 15 exact synonyms incl. refinery finance vocabulary (GRM/crude cost/energy cost) → inherited `revenue`/`cost` |
| `narratives.json` | subject/metric voice + **12 executive narrative templates** (throughput, yield, margin, energy, maintenance, reliability, safety, quality, turnaround, shutdown, forecast, capacity) |
| `glossary.json` | **20 terms** (CDU/VDU/FCC/HCU/CCR/DCU/DHT/HGU/SRU, GRM, EII/SEC, F&L, WABT, T&I, crude assay, RON/MON, crack spread, nameplate, DCS, transmix) |
| `_meta.json` | v1.0.0, `ekl-1`, status approved |

**Concepts (27 own), each with engineering / process / DCS / SAP / lab aliases (351 aliases,
density 8.0):**
- **KPIs / measures (21):** refinery_throughput (throughput), unit_utilization (utilization),
  oee (utilization), product_yield (utilization), gross_refining_margin (margin),
  specific_energy_consumption (cost), steam_consumption (cost), power_import (cost),
  hydrogen_consumption (cost), catalyst_activity (performance), product_recovery (utilization),
  refinery_loss (outcome), unit_downtime (tenure), mtbf (tenure), mttr (tenure),
  turnaround_duration (tenure), shutdown_frequency (outcome), sulfur_content (outcome),
  octane (rating), flash_point (rating), inventory (inventory).
- **Dimensions (6):** process_unit (CDU/VDU/FCC/HCU/CCR/coker/DHT/HGU/SRU), crude (feedstock +
  assay), product_blend (naphtha/gasoline/diesel/ATF/SKO/LPG/fuel oil/bitumen/residue),
  storage_tank, process_equipment (furnaces/reactors/columns/exchangers), maintenance_type.

Every `concept_role` is a valid `ConceptRole` (the Compatibility-Bridge guardian), so nothing
downstream changes shape. Where the enum has no exact role, the closest honest fit was chosen and
documented in each `meaning` (yield/recovery/OEE→`utilization`; SEC/steam/power/H2→`cost`;
loss/sulfur/shutdowns→`outcome`; MTBF/MTTR/downtime/turnaround→`tenure`; octane/flash→`rating`).

## 2. Inheritance & reuse (never duplicate)

`inherits: ["core/time", "core/geography", "core/finance", "core/assets"]` — **core modules only**.
The EKL inherits `core/` modules, never peer packs, so the "never duplicate Pipeline/Retail
concepts" rule was honoured by **authoring only refinery-distinct vocabulary**:
- **Reused `core/assets.asset_uptime`** to carry the **Equipment Availability** KPI (no duplicate
  availability concept); `facility` → the refinery site; `asset` → related generic equipment.
- **Reused `core/finance`** `revenue`/`cost`; refinery finance terms (GRM feed cost, energy cost,
  product sales value) map onto them via synonyms.
- **Did not re-author** pipeline's pressure/pump/valve/generic-energy or retail's fuel concepts.
  Refinery energy is modelled as the refinery-specific `specific_energy_consumption` (EII/SEC) plus
  distinct utility measures (steam/power/hydrogen), not pipeline's pumping `energy_consumption`.

Effective concept set = **44** (27 own + 17 inherited). Inheritance validated (no cycles, targets known).

*Honest note:* MTBF/MTTR and turnaround/shutdown vocabulary overlap the pipeline pack's reliability
terms at the alias level. Peer packs can't inherit each other, so each domain legitimately carries
its own reliability vocabulary; a shared `core/reliability` module would be the DRY fix but is
deferred (it would touch shared infra used by all packs and the goldens — out of scope here).

## 3. Coverage

| metric | value |
|---|---|
| own / effective concepts | 27 / 44 |
| aliases (total / density) | **351 / 8.0** |
| KPIs (fully authored) | 23 |
| dimensions / relationships / rules / glossary | 8 / 17 / 12 / 20 |
| **overall coverage score** | **0.90** (highest of all packs) |
| unknown (referenced-but-undefined) concepts | 0 |

## 4. Validation

Deterministic validator over the composed pack: **0 errors, 0 warnings.** Enforced and passed:
valid `ConceptRole` for every concept; **unique aliases across own concepts**; all
kpi/dimension/relationship/rule/glossary references resolve; every KPI has a valid direction;
`inherits` targets exist with no cycle; `ekl-1` compatibility; status approved. *(One warning was
caught and fixed during validation: octane's alias `mon` (Motor Octane Number) shadowed core/time's
`month` abbreviation — dropped, RON retained, so a `mon` column stays month.)*

## 5. Approval & Publishing

`_meta.status = "approved"`. The gated runtime store loads the pack (**business units 8 → 9**,
`packs_rejected = 0`). The offline embedding index was rebuilt (`generic/hpcl_refinery`, 44
concepts, 384-d, **cached & fresh**). The live backend serves all **four** HPCL packs
(`hpcl_refinery`, `hpcl_pipeline`, `hpcl_retail`, `hpcl_terminal`).

## 6. Benchmark

### Domain Detection
- **Synthetic refinery schema** (crude_throughput, cdu_utilization, distillate_yield, grm,
  specific_energy_consumption, catalyst_activity, sulfur_content, mtbf, turnaround_duration,
  process_unit, product_blend; tables refinery_ops/unit_yields) → **hpcl_refinery, confidence 1.0,
  11/11 columns resolved.**
- **8-industry evaluation — no hijack.** Every industry keeps its own domain, **byte-identical to
  before this pack**: retail 1.0, finance 1.0, manufacturing 0.94, logistics 0.69, saas 0.74,
  healthcare 0.80 (imp 0), insurance 0.68 (imp 0), energy → hpcl_pipeline 0.92. **`hpcl_refinery`
  wins none of the generic benchmarks** — the OEE/Yield/Downtime overlap with Manufacturing did
  **not** flip Manufacturing, because refinery aliases were kept refinery-specific (no exact
  `oee_pct`/`yield_percent`/`downtime_hours`) and its table-tokens are refinery-only.

### Concept Resolution / Embedding Recall (novel-synonym benchmark)
48 novel refinery columns (engineering/process/lab vocabulary), against the pack in isolation:

| metric | value |
|---|---|
| recall (resolved / probes) | **48 / 48 = 1.00** |
| role accuracy | **1.00** |
| **false positives** (10 negatives) | **0** |

Examples: `crude_run`/`cdu_throughput`→Refinery Throughput, `distillate_yield`/`conversion`→Yield,
`crack_spread`/`gross_product_worth`→GRM, `energy_intensity`/`mbtu_per_bbl`→SEC,
`wabt`/`catalyst_deactivation`→Catalyst Activity, `fuel_and_loss`/`flare_loss`→Refinery Loss,
`mean_time_between_failures`→MTBF, `research_octane`→Octane, `hydrocracker`/`fired_heater`→process
unit/equipment. Negatives (`invoice_number`, `parking_slot_no`, `cafeteria_menu_id`, …) all stayed OTHER.

### Alias Coverage
351 aliases across 27 concepts (density 8.0) — process-unit names (CDU/VDU/FCC/HCU/CCR/DCU/DHT/HGU/SRU),
engineering abbreviations (GRM/SEC/EII/WABT/MTBF/MTTR/F&L/RON), product grades, plural/snake/camel
variants and SAP-PM work-order terms; kept refinery-specific to avoid colliding with generic
benchmark / golden columns.

### Regression
- **Full suite: 1190 passed, 3 failed** — the 3 are the documented pre-existing failures; **zero
  net-new failures.** The only test change was the dashboard business-unit count 8 → 9. (Unlike the
  pipeline pack, refinery vocabulary does not touch the acquisition DDL fixtures, so no acquisition
  tests needed updating.)
- **Goldens byte-stable:** all consistency / snapshot / rendered-output tests pass identically; no
  golden dataset is refinery data, and no benchmark domain reclassified.

### Executive-narrative / dashboard / presentation / recommendation quality — honest status
The pack **supplies** everything these surfaces read for a refinery dataset: high-confidence domain
detection (1.0), 23 KPI concepts + directions, **12 executive narrative templates**, and per-KPI
**business questions + executive decisions** (increase throughput, optimize crude slate, improve
catalyst, schedule turnaround, reduce energy, reduce sulfur, optimize blending, increase recovery,
increase reliability, replace equipment). Executive-narrative *readiness* is therefore materially
improved. I did **not** run an end-to-end dashboard/deck/memo because **no real refinery dataset is
loaded**, so I am not claiming measured artifact quality — that is verified only at the knowledge
layer (see gaps).

## 7. Knowledge Gaps & Future Extensions

- **No live refinery dataset** → end-to-end dashboard/deck/memo quality is unmeasured; knowledge is
  in place. Recommended next: load a refinery ops / yield-accounting extract and run the full pipeline.
- **Blending & product specs** are covered at KPI/glossary level (octane, flash, sulfur); a deeper
  blending sub-model (RVP, cetane, pour point, viscosity, recipe optimisation) is a future extension.
- **Crude assay** is a dimension + glossary term, not yet a structured assay model (TBP cuts, K-factor).
- **Process-safety** is represented via shutdown_frequency; a dedicated PSM sub-pack (LOPC, Tier-1/2
  events, near-misses) could deepen it.
- **Shared `core/reliability` module** (MTBF/MTTR/availability/downtime) would remove the
  refinery↔pipeline reliability-vocabulary overlap — deferred to avoid touching shared infra.
- **Utilities depth** (cooling water, fuel gas balance, flare recovery, captive power) is partly
  covered (steam/power/hydrogen); a utilities sub-pack is a natural extension.

## Success criteria — status
| Criterion | Status |
|---|---|
| Validates cleanly | ✅ 0 errors / 0 warnings |
| Publishes successfully | ✅ approved, gated store loads it (BUs 8→9), index built |
| Integrates with EKL | ✅ inherits core, projects via ConceptRole bridge, live-served |
| Improves refinery terminology recognition | ✅ 48/48 novel-synonym recall, 0 FP; refinery schema → domain 1.0 |
| Improves executive narrative generation | ✅ 23 KPIs + 12 narrative templates + questions/decisions (knowledge-layer) |
| Zero regressions | ✅ 1190/3 byte-identical; goldens stable; no hijack |
| Deterministic behavior | ✅ file-based, deterministic resolver + calibrated thresholds unchanged |
