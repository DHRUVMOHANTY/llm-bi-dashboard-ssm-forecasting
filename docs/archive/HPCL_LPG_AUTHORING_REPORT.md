# HPCL LPG Operations — Enterprise Knowledge Pack (Phase 53D)

> A production knowledge pack for **LPG bottling & distribution** — cylinder lifecycle, filling,
> testing, dispatch, distributor network, safety, inventory and logistics. **Knowledge only:** no
> runtime, EKL, Semantic-Parser, Governance, StoryPlan or Embedding-Provider change.

Date: 2026-07-03 · Pack: `generic/hpcl_lpg` v1.0.0 · Status: **approved, published, live-served**
· Model unchanged (`all-MiniLM-L6-v2`) · Thresholds unchanged.

---

## 1. What was authored

All 9 pack files under `knowledge/organizations/generic/hpcl_lpg/`:

| file | content |
|---|---|
| `ontology.json` | **30 own concepts** + 12 LPG table-tokens |
| `kpis.json` | **21 KPIs** (the brief's full list) each with business/executive/operational meaning, formula, thresholds, related KPIs, business questions, executive decisions, narrative template |
| `dimensions.json` | 10 dimensions with drill hierarchies (region▸plant▸carousel; distributor▸route; cylinder lifecycle) |
| `relationships.json` | **18 links mapping the full LPG lifecycle** LPG → storage (bullet) → filling → testing → dispatch → distributor → customer, plus reliability/safety links |
| `business_rules.json` | 13 rules incl. the brief's polarity rules (fill↑, leak↓, compliance↑, loss↓, utilization↑, OTD↑, downtime↓, complaints↓) + bounds/plausibility |
| `synonyms.json` | 13 exact synonyms incl. LPG finance vocabulary (cylinder/refill revenue, distribution cost) → inherited `revenue`/`cost` |
| `narratives.json` | subject/metric voice + **10 executive narrative templates** (plant throughput, filling, dispatch, safety, inventory, leak detection, compliance, distributor performance, maintenance, forecast) |
| `glossary.json` | 17 terms (cylinder float, water-bath test, statutory testing, OTD/OTIF, bullet/mounded storage, gas agency, bobtail, DBC/NPC, SV/MEV, ESD, recovery rate) |
| `_meta.json` | v1.0.0, `ekl-1`, status approved |

**Concepts (30 own), each with SAP / ERP / distributor / plant / cylinder aliases (352 aliases,
density 7.5):**
- **KPIs / measures (20):** cylinders_filled (throughput), dispatch_volume (throughput),
  cylinder_turnaround_time (tenure), cylinder_utilization (utilization), delivery_time (tenure),
  on_time_delivery (outcome), leak_rate (outcome), safety_incidents (outcome), quality_pass_rate
  (outcome), inventory_accuracy (outcome), plant_utilization (utilization), truck_utilization
  (utilization), distributor_service_level (outcome), customer_complaints (outcome), cylinder_loss
  (outcome), cylinder_recovery (utilization), emergency_shutdowns (outcome), plant_downtime
  (tenure), maintenance_compliance (outcome), cylinder_inventory (inventory).
- **Dimensions (10):** lpg_plant, cylinder, cylinder_status (filled/empty/rejected/repair/scrap),
  bullet_tank, filling_machine (carousel), distributor, customer_segment
  (domestic/commercial/industrial/auto), delivery_route, test_type, truck.

Every `concept_role` is a valid `ConceptRole` (the Compatibility-Bridge guardian). Where the enum
has no exact role, the closest honest fit was chosen and documented in each `meaning`
(turnaround/delivery/downtime→`tenure`; leak/safety/OTD/loss/complaints/recovery→`outcome` or
`utilization`; cylinder stock→`inventory`).

## 2. Inheritance & reuse (never duplicate)

`inherits: ["core/time", "core/geography", "core/finance", "core/assets"]` — **core modules only**.
The EKL inherits `core/` modules, never peer packs, so the "never duplicate core/retail/pipeline/
refinery concepts" rule was honoured by **authoring only LPG-distinct vocabulary**:
- **Reused `core/assets.asset_uptime`** for the **Equipment Availability** KPI; **`facility`** for
  the plant/site — deliberately did **not** alias bare "plant" on `lpg_plant`, so a `plant` column
  falls to inherited `facility` (no shadow warning, no Manufacturing-benchmark collision).
- **Reused `core/finance`** `revenue`/`cost` via synonyms.
- **Did not re-author** refinery's `storage_tank` (LPG uses the distinct `bullet_tank` — mounded
  bullets / spheres) or refinery's `inventory` (LPG uses `cylinder_inventory`); did not re-author
  retail's fuel or pipeline's pressure/flow concepts.

Effective concept set = **47** (30 own + 17 inherited). Inheritance validated (no cycles, targets known).

*Honest note:* reliability/safety vocabulary (leak_rate, emergency_shutdowns, downtime) overlaps the
pipeline pack at the alias level. Peer packs can't inherit each other, so each domain carries its
own; a shared `core/reliability` module would be the DRY fix but is deferred (touches shared infra).

## 3. Coverage

| metric | value |
|---|---|
| own / effective concepts | 30 / 47 |
| aliases (total / density) | **352 / 7.5** |
| KPIs (fully authored) | 21 |
| dimensions / relationships / rules / glossary | 10 / 18 / 13 / 17 |
| **overall coverage score** | **0.90** |
| unknown (referenced-but-undefined) concepts | 0 |

## 4. Validation

Deterministic validator over the composed pack: **0 errors, 0 warnings.** Enforced and passed:
valid `ConceptRole` for every concept; **unique aliases across own concepts**; all
kpi/dimension/relationship/rule/glossary references resolve; every KPI has a valid direction;
`inherits` targets exist with no cycle; `ekl-1` compatibility; status approved. *(One warning was
caught and fixed during validation: `cylinder.related` pointed at `cylinder_batch`, which was folded
into aliases rather than defined as a concept — repointed to `cylinder_inventory`.)*

## 5. Approval & Publishing

`_meta.status = "approved"`. The gated runtime store loads the pack (**business units 9 → 10**,
`packs_rejected = 0`). The offline embedding index was rebuilt (`generic/hpcl_lpg`, 47 concepts,
384-d, **cached & fresh**). The live backend serves all **five** HPCL packs (`hpcl_lpg`,
`hpcl_refinery`, `hpcl_pipeline`, `hpcl_retail`, `hpcl_terminal`).

## 6. Benchmark

### Domain Detection
- **Synthetic LPG schema** (cylinders_filled, dispatch_volume, cylinder_turnaround_time, leak_rate,
  on_time_delivery, cylinder_loss, plant_utilization, distributor, cylinder_status, delivery_route;
  tables lpg_bottling/cylinder_dispatch) → **hpcl_lpg, confidence 1.0, 10/10 columns resolved.**
- **8-industry evaluation — no hijack.** Every industry keeps its own domain, **byte-identical to
  before this pack**: retail 1.0, finance 1.0, manufacturing 0.94, logistics 0.69, saas 0.74,
  healthcare 0.80 (imp 0), insurance 0.68 (imp 0), energy → hpcl_pipeline 0.92. **`hpcl_lpg` wins
  none of the generic benchmarks** — the dispatch/delivery/truck overlap with Logistics did **not**
  flip Logistics, because LPG aliases were kept LPG-specific (cylinder/bottling/distributor) and its
  table-tokens are LPG-only.

### Concept Resolution / Embedding Recall (novel-synonym benchmark)
51 novel LPG columns (SAP/ERP/distributor/plant/cylinder vocabulary), against the pack in isolation:

| metric | value |
|---|---|
| recall (resolved / probes) | **51 / 51 = 1.00** |
| role accuracy | **1.00** |
| **false positives** (10 negatives) | **0** |

Examples: `filled_cylinders`/`cylinders_bottled`→Cylinders Filled, `otif`→On-Time Delivery,
`gas_leak`/`cylinder_leak`→Leak Rate, `near_miss`/`lost_time_injuries`→Safety Incidents,
`first_pass_yield`→Quality Pass Rate, `empties_recovered`→Cylinder Recovery,
`mounded_bullet`→Bullet Tank, `filling_carousel`→Filling Carousel, `gas_agency`→Distributor.
Negatives (`invoice_number`, `parking_slot_no`, `cafeteria_menu_id`, …) all stayed OTHER.

### Alias Coverage
352 aliases across 30 concepts (density 7.5) — cylinder-lifecycle terms, distributor/plant
vocabulary, SAP-PM and industry abbreviations (OTD/OTIF/LTIFR/FPY/ESD/DBC/NPC), plural/snake/camel
variants; kept LPG-specific to avoid colliding with generic benchmark / golden columns.

### Regression
- **Full suite: 1190 passed, 3 failed** — the 3 are the documented pre-existing failures; **zero
  net-new failures.** The only test change was the dashboard business-unit count 9 → 10. (LPG
  vocabulary does not touch the acquisition DDL fixtures, so no acquisition tests needed updating.)
- **Goldens byte-stable:** all consistency / snapshot / rendered-output tests pass identically; no
  golden dataset is LPG data, and no benchmark domain reclassified.

### Executive-narrative / dashboard / presentation / recommendation quality — honest status
The pack **supplies** everything these surfaces read for an LPG dataset: high-confidence domain
detection (1.0), 21 KPI concepts + directions, **10 executive narrative templates**, and per-KPI
**business questions + executive decisions** (increase filling capacity, schedule maintenance,
improve leak detection, increase inspections, optimize dispatch, expand distributor network, reduce
inventory losses, improve customer service, increase safety compliance). Executive-narrative
*readiness* is therefore materially improved. I did **not** run an end-to-end dashboard/deck/memo
because **no real LPG dataset is loaded**, so I am not claiming measured artifact quality — that is
verified only at the knowledge layer (see gaps).

## 7. Knowledge Gaps & Future Extensions

- **No live LPG dataset** → end-to-end dashboard/deck/memo quality is unmeasured; knowledge is in
  place. Recommended next: load a bottling-plant / distributor extract and run the full pipeline.
- **Cylinder-tracking depth** (per-serial genealogy, IoT / barcode scan events, statutory-test due
  dates) is modelled at the dimension level; a per-cylinder event sub-model is a future extension.
- **Pricing / subsidy** (domestic subsidy, DBTL/PAHAL, connection economics) is out of scope here —
  a demand/subsidy sub-pack could inherit from this one.
- **Auto-LPG dispensing** (station-level dispensing, akin to retail) is represented only via the
  customer segment; a dedicated auto-LPG sub-pack is possible.
- **Shared `core/reliability` module** (leak/downtime/ESD/availability) would remove the
  LPG↔pipeline↔refinery reliability-vocabulary overlap — deferred to avoid touching shared infra.

## Success criteria — status
| Criterion | Status |
|---|---|
| Validates cleanly | ✅ 0 errors / 0 warnings |
| Publishes successfully | ✅ approved, gated store loads it (BUs 9→10), index built |
| Integrates with EKL | ✅ inherits core, projects via ConceptRole bridge, live-served |
| Improves LPG terminology recognition | ✅ 51/51 novel-synonym recall, 0 FP; LPG schema → domain 1.0 |
| Improves executive narrative generation | ✅ 21 KPIs + 10 narrative templates + questions/decisions (knowledge-layer) |
| Zero regressions | ✅ 1190/3 byte-identical; goldens stable; no hijack |
| Deterministic behavior | ✅ file-based, deterministic resolver + calibrated thresholds unchanged |
