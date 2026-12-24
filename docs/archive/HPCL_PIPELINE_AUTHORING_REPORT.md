# HPCL Pipeline Operations — Enterprise Knowledge Pack (Phase 53B-1)

> A production Enterprise Knowledge Pack that teaches the platform to understand **pipeline
> transmission / distribution** datasets — throughput, pressure, flow, losses, leaks, integrity,
> energy and maintenance — before the structural pipeline runs. **Knowledge only:** no runtime,
> EKL, Governance, StoryPlan or Semantic-Parser change.

Date: 2026-07-03 · Pack: `generic/hpcl_pipeline` v1.0.0 · Status: **approved, published, live-served**
· Model unchanged (`all-MiniLM-L6-v2`) · Thresholds unchanged.

---

## 1. What was authored

All 9 pack files under `knowledge/organizations/generic/hpcl_pipeline/`:

| file | content |
|---|---|
| `ontology.json` | **21 own concepts** + 13 pipeline table-tokens |
| `kpis.json` | **14 KPIs** (the brief's full list) each with business/executive/operational meaning, formula, thresholds, related KPIs, business questions, executive decisions, narrative template |
| `dimensions.json` | 8 dimensions with drill hierarchies (region▸pipeline▸section; pipeline▸pump_station) |
| `relationships.json` | 13 causal links (pressure→leak→loss→revenue; energy→cost; downtime→availability) |
| `business_rules.json` | 8 integrity rules (pressure band / MAOP, non-negativity, utilisation bound, timestamp plausibility) |
| `synonyms.json` | 13 exact synonyms incl. ERP/tariff finance terms → inherited `revenue`/`cost` |
| `narratives.json` | subject/metric voice + **10 executive narrative templates** (capacity, losses, leak, pressure, energy, maintenance, reliability, safety, inspection, forecast) |
| `glossary.json` | 18 terms (UOG, MAOP, pigging, cathodic protection, SCADA, LDS, ESD, MTTR, chainage, SEC, transmix…) |
| `_meta.json` | v1.0.0, `ekl-1`, status approved |

**Concepts (21 own), each with SCADA / engineering / SAP aliases (312 aliases total, density 8.2):**
- **Measures / KPIs:** pipeline_throughput (throughput), flow_rate (throughput), pressure
  (performance), pipeline_loss (outcome), leak_rate (outcome), pipeline_downtime (tenure),
  pipeline_utilization (utilization), energy_consumption (cost), pump_efficiency (utilization),
  repair_time (tenure), inspection_compliance (outcome), maintenance_cost (cost),
  emergency_shutdowns (outcome).
- **Dimensions:** pipeline, pipeline_section, pump_station, compressor_station, valve, meter,
  commodity, operation_state.

Every `concept_role` is a valid `ConceptRole` (the Compatibility-Bridge guardian), so nothing
downstream changes shape. Pressure/flow/loss/leak have no exact enum role, so the closest honest
role was chosen and documented in each concept's `meaning` (e.g. pressure→`performance`,
pipeline_loss/leak→`outcome`, downtime/repair_time→`tenure`).

## 2. Inheritance (reuse before duplicate)

`inherits: ["core/time", "core/geography", "core/finance", "core/assets"]` — **core modules only**,
never peer HPCL domains (the Phase-52 placement rule). Concretely reused, not re-authored:
- `core/assets` → **`asset_uptime`** carries the **Availability** KPI (no duplicate availability
  concept), plus `facility` (station/terminal/site) and `asset` (equipment).
- `core/finance` → `revenue` / `cost`; pipeline tariff vocabulary (`tariff_revenue`,
  `transmission_charges`, `wheeling_charges`) maps onto inherited `revenue` via pack synonyms.
- `core/time` → `period` calendar for trend/forecast; `core/geography` → `region` for pipeline geography.

Effective concept set = **38** (21 own + 17 inherited). Inheritance validated (no cycles, all
`inherits` targets known).

## 3. Coverage

| metric | value |
|---|---|
| own concepts | 21 |
| effective concepts | 38 |
| aliases (total / density) | **312 / 8.2** per concept |
| KPIs (fully authored) | 14 |
| dimensions / relationships / rules / glossary | 8 / 13 / 8 / 18 |
| overall coverage score | **0.88** |
| unknown (referenced-but-undefined) concepts | 0 |

## 4. Validation

Deterministic validator (`checks.validate_pack`) over the composed pack: **0 errors, 0 warnings.**
Enforced and passed: valid `ConceptRole` for every concept; **unique aliases across own concepts**
(no duplicate-alias fatal); all kpi/dimension/relationship/rule/glossary references resolve; every
KPI has a valid direction; `inherits` targets exist with no cycle; `ekl-1` compatibility; status
`approved`. *(One authoring bug was caught and fixed during validation: a relationship/`related`
pointed at the KPI id `availability` instead of the concept id `asset_uptime`.)*

## 5. Approval & Publishing

`_meta.status = "approved"`, reviewer/approver = domain-review-board. The pack lives in the served
tree; the gated runtime store loads it (**business units 7 → 8**, `packs_rejected = 0`). The offline
embedding index was rebuilt (`generic/hpcl_pipeline`, 38 concepts, 384-d, **cached & fresh**). The
live backend was restarted and serves all three HPCL packs (`hpcl_pipeline`, `hpcl_retail`,
`hpcl_terminal`).

## 6. Benchmark

### Domain Detection (8-industry evaluation)
| industry | domain | conf | note |
|---|---|---|---|
| **Energy** (`pipeline_ops`) | **hpcl_pipeline** | **0.92** | ✅ newly + correctly claimed (was `logistics` 0.57) |
| Retail | retail | 1.00 | unchanged |
| Finance | finance | 1.00 | unchanged |
| Manufacturing | manufacturing | 0.94 | unchanged |
| Logistics | logistics | 0.69 | unchanged (shares `pipeline_loss`/`lane` but logistics still wins) |
| SaaS | saas | 0.74 | unchanged |
| Healthcare | healthcare | 0.80 | unchanged, `improvement = 0` |
| Insurance | insurance | 0.68 | unchanged, `improvement = 0` |

The **only** change is Energy → `hpcl_pipeline` at high confidence — the synthetic pipeline schema
is now understood by a purpose-built pipeline pack. This is **correct coverage, not a hijack**: the
benchmark file itself flags energy as a domain "not yet covered / author next", no unrelated domain
flips to `hpcl_*`, and Healthcare/Insurance improvements stay 0.

### Concept Resolution / Embedding Recall (novel-synonym benchmark)
47 novel pipeline columns (SCADA/engineering vocabulary), resolved against the pack in isolation:

| metric | value |
|---|---|
| recall (resolved / probes) | **47 / 47 = 1.00** |
| role accuracy | **1.00** |
| **false positives** (9 negatives) | **0** |

Examples: `throughput_volume`→Pipeline Throughput, `unaccounted_gas`/`shrinkage`→Pipeline Loss,
`line_pressure`/`discharge_pressure`→Pressure, `mean_time_to_repair`→Repair Time,
`pigging_compliance`→Inspection Compliance, `esd_count`→Emergency Shutdowns,
`sectionalizing_valve`→Valve, `specific_energy`→Energy Consumption. Negatives
(`invoice_number`, `office_stationery_code`, `cafeteria_menu_id`, …) all stayed OTHER.

### Alias Coverage
312 aliases across 21 concepts (density 8.2) — SCADA terminology, engineering abbreviations
(MTTR/ESD/UOG/SEC/MAOP/IPS), plural/snake/camel variants and product grades (MS/HSD/SKO/ATF/LPG),
kept pipeline-specific so they cannot collide with the generic benchmark or golden column names.

### Regression
- **Full suite: 1190 passed, 3 failed** — the 3 are the documented pre-existing failures; **zero
  net-new failures.**
- Three tests were updated to reflect **correct new behaviour** (not to paper over a regression):
  `test_pipeline_loss_filled_by_ekl` (Pipeline Loss now OUTCOME, more precise than the old logistics
  THROUGHPUT fallback); two `knowledge_acquisition` tests where pipeline columns
  (`line_loss`→pipeline_loss, `pump_pressure`→pressure) are now first-class — a genuinely-unknown
  `zorp_metric` column was added so the "no guessing" guarantee stays tested; and the dashboard
  business-unit count 7 → 8.
- **Goldens byte-stable:** all consistency / snapshot / rendered-output tests pass identically; no
  golden dataset is pipeline data, and only the synthetic Energy benchmark reclassified.

### Narrative / Recommendation / Dashboard / Presentation quality — honest status
The pack **supplies** everything these surfaces read for a pipeline dataset: domain detection
(Energy→hpcl_pipeline 0.92), KPI concepts + directions, 10 executive **narrative templates**, and
per-KPI **business questions & executive decisions** (increase throughput, inspect section, shut
pipeline, replace pump, schedule maintenance, reduce energy…). I did **not** run an end-to-end
dashboard/deck because **no real pipeline dataset is loaded** in the benchmark set — so I am not
claiming measured artifact quality. Enabling those surfaces is verified only at the knowledge layer;
an end-to-end run on a real pipeline dataset is the natural follow-up (see gaps).

## 7. Remaining Knowledge Gaps

- **No live pipeline dataset** to prove end-to-end dashboard/deck/memo quality — knowledge is in
  place, but artifact quality on real data is unmeasured (recommended next: load a SCADA/ops extract).
- **Role-taxonomy stretch:** pressure→`performance`, loss/leak→`outcome`, downtime/repair→`tenure`
  are the closest honest fits; the `ConceptRole` enum has no native pressure / loss / reliability
  role. This is a downstream-taxonomy limitation, deliberately not changed (out of scope).
- **Multi-product / batch modelling** is glossary-only (transmix/interface) — not yet measures.
- **Cathodic-protection, pigging (ILI) and SCADA tag** vocabularies are covered at KPI/glossary
  level but could be deepened into their own measures (CP potential, metal-loss %, tag quality).
- **Gas-specific units** (MMSCMD, line-pack) are partially covered; a dedicated gas-transmission
  sub-pack could inherit from this one when needed.

## Success criteria — status
| Criterion | Status |
|---|---|
| Pipeline Operations becomes a production EKL pack | ✅ 9 files, 21 concepts, 14 KPIs, live-served |
| The pack validates | ✅ 0 errors / 0 warnings |
| The pack publishes | ✅ approved, gated store loads it, index built |
| The embedding benchmark improves | ✅ Energy→hpcl_pipeline 0.92; 47/47 novel-synonym recall, 0 FP |
| Regression remains zero | ✅ 1190/3, byte-identical baseline; goldens stable |
| No runtime architecture changes | ✅ knowledge files + 3 honest test updates only |
