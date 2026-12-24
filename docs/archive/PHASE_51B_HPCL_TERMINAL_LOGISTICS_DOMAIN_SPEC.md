# Phase 51B — Canonical Enterprise Domain Specification: **HPCL Terminal Logistics (Gate / Depot Operations)**

> Permanent business reference for HPCL terminal/depot truck-logistics operations. Consumed by future
> Knowledge Packs, Governance, NarrativeGraph, Dashboard generation and StoryPlan. **Documentation only.**

### Evidence legend
- 🟢 **Verified** — real dataset column in `Downloads/` **or** existing platform code/pack.
- 🔵 **Industry Standard** — standard terminal/depot logistics practice (public domain).
- 🟡 **Assumption** — reasonable inference; not confirmed for HPCL.
- 🟣 **Recommendation** — proposed to author/build.

**Primary evidence datasets (🟢):**
- `gate_traffic.csv` (94,719 rows) — `traffic_id, cargo_id, truck_number, entry_date, entry_time,
  exit_time, cargo_type, commodity, operation_type, gate_used, dwell_time_minutes, load_weight_tons,
  driver_waiting_time`. **⚠ `entry_date` is corrupt (year `+200000`) — unusable as a time spine (🟢).**
- `Future_Truck_Forecast_With_Predictions.csv` (4,000 rows) — `Date, Hour, Commodity, Dry_Cargo_Type,
  Operation, Customer, Storage_Type, Declared_Qty_Tons, Truck_Capacity_Tons, Gate_No, Gate_Lanes,
  Gate_Capacity_Trucks_Per_Hour, Peak_Hour_Flag, Predicted_Truck_Count, Gate_Utilization,
  Congestion_Index, Traffic_Level`. **Clean dates → use this for any trend/forecast (🟢).**

### ⚠️ Unification statement (read first)
The platform ships `knowledge/organizations/generic/logistics/` — but it is **ontology-only** and models
**shipment / pipeline** logistics (`throughput_volume`, `transit_loss` a.k.a. pipeline/line loss,
`transit_time`, `carrier`, `route`; inherits `core/{time,geography,finance}`). **Terminal / gate
operations are a different sub-domain** (trucks, gates, dwell, congestion, capacity) that the current
pack does **not** cover. HPCL Terminal Logistics is therefore a **new BU pack
`organizations/hpcl/terminal`** that **inherits `core/{time,geography,finance}`, REUSES `throughput_volume`
from generic/logistics via fallback, and ADDS the gate-ops concepts**. Every section marks REUSE vs ADD.
This is not a second logistics system — it specialises the thin one that exists.

---

## 1. Business Overview

- **Purpose (🔵):** move bulk product/cargo in and out of a terminal/depot efficiently — controlling
  truck flow through gates, minimising dwell/turnaround and congestion, and maximising gate throughput
  against fixed capacity.
- **Business model (🔵):** a **capacity-and-throughput** operation, not a revenue operation. "Value" is
  measured as tons/trucks moved per unit time at low cost and within service-level commitments — the
  terminal is a cost/throughput centre feeding secondary logistics to retail (see the Retail spec).
- **Revenue drivers (🟡):** terminal logistics is largely **not revenue-bearing** in the data; throughput
  enables downstream retail revenue. (No revenue column exists — 🟢.) Any "revenue" is
  demurrage/handling (🔵, not in data).
- **Cost drivers (🔵/🟢):** `driver_waiting_time` (demurrage/idle-cost), `dwell_time_minutes` (asset &
  labour occupancy), congestion (`Congestion_Index`), under-utilised gate capacity (idle infrastructure),
  overtime at peak hours (`Peak_Hour_Flag`).
- **Operational objectives (🟢/🔵):** raise gate utilisation toward (not beyond) capacity; cut dwell &
  driver-wait; smooth peak-hour congestion; hit turnaround SLAs; match `Predicted_Truck_Count` to lane
  staffing.
- **Executive objectives (🔵):** de-bottleneck the terminal, defer/justify capital (new gates/lanes) with
  utilisation evidence, protect downstream supply reliability, control demurrage cost.

---

## 2. Business Process (operational workflow)

**Truck movement lifecycle (🟢 columns map directly):**

```
Truck Arrival / Appointment
        ↓  (driver_waiting_time — queue before gate)
Gate Entry (entry_time, gate_used)
        ↓
Weighbridge — Tare weigh   (🔵 implied; load_weight_tons captured)
        ↓
Loading / Unloading  (operation_type: Loading / Export / Import)
        ↓  (dwell_time_minutes = time inside terminal)
Weighbridge — Gross weigh  (🔵)
        ↓
Gate Exit (exit_time)   →  Turnaround = exit − entry
        ↓
Delivery downstream (to retail outlets / customers: Tata Steel, FCI …)
```

**Grain (🟢):** `gate_traffic` = **one row per truck movement** (`traffic_id`); `Future_Truck_Forecast`
= **one row per Gate × Commodity × Hour × Day** (aggregate throughput + forecast). Two complementary
grains: **transactional** (movement-level) and **planning** (gate-hour-level).

---

## 3. Enterprise Systems

*All 🔵 Industry-Standard / 🟡 Assumption — HPCL's actual stack is **not** claimed.*

| System | Owns (typical) | Tag |
|---|---|---|
| **Terminal Automation System (TAS)** | gate-in/out, truck ID, bay allocation, loading arm control, `dwell`, `load_weight` | 🔵 |
| **Weighbridge system** | tare/gross weights → `load_weight_tons` | 🔵 |
| **SAP TM (Transportation Mgmt)** | trip/shipment planning, carrier, appointment | 🔵 |
| **SAP IS-Oil / MM** | product/material movements, stock at depot | 🔵 |
| **SAP PM / IBM Maximo** | gate/loading-arm/weighbridge asset maintenance & downtime | 🔵 |
| **SCADA / DCS** | tank levels, flow, safety interlocks at the terminal | 🔵 |
| **Gate Access Control / RFID / ANPR** | `truck_number`, entry/exit timestamps | 🟡 |
| **Queue / Yard-management** | `driver_waiting_time`, congestion, slot booking | 🔵 |
| **Power BI / Tableau** | terminal-ops reporting | 🔵 |
| **Forecast engine (this platform)** | `Predicted_Truck_Count`, `Gate_Utilization`, `Congestion_Index` | 🟢 (columns present) |

**Contribution to this model:** movement facts (`dwell`, `load_weight`, entry/exit) from **TAS +
weighbridge + access-control**; capacity/lanes from **terminal master**; congestion/utilisation/forecast
from the **planning layer** (already in `Future_Truck_Forecast`).

---

## 4. Typical Database Model

*Structure 🔵/🟡; **fact grains & columns are 🟢** (mirror the two datasets). Names illustrative, not HPCL's.*

**Fact tables**
- `fact_truck_movement` (🟢 grain = one truck movement) — PK `traffic_id`; FKs `cargo_id, gate_id,
  commodity_id, operation_id, date_id`; measures `dwell_time_minutes, driver_waiting_time,
  load_weight_tons, turnaround_minutes` (derived exit−entry).
- `fact_gate_hour` (🟢 grain = Gate × Commodity × Hour × Day) — PK `(gate_id, commodity_id, date_id,
  hour)`; measures `declared_qty_tons, truck_capacity_tons, gate_capacity_trucks_per_hour,
  predicted_truck_count, gate_utilization, congestion_index`; attr `peak_hour_flag, traffic_level`.

**Dimension tables**
- `dim_gate` (PK `gate_id` = `Gate-A/B/C` / `Gate 1..4`) — lanes (`Gate_Lanes`), capacity, location. SCD2.
- `dim_commodity` (PK `commodity_id`) — Iron Ore, Machinery, … + `cargo_type`/`Dry_Cargo_Type` (Dry Bulk,
  Break Bulk), `storage_type`.
- `dim_operation` (Loading/Unloading; Export/Import).
- `dim_customer` (PK `customer_id`) — Tata Steel, FCI … (🟢 in Future_Truck).
- `dim_truck` (PK `truck_number`) — vehicle/asset register (🟢 gate_traffic).
- `dim_date` + `dim_hour` — **from `core/time` (🟢)** + hour-of-day; enables peak analysis.

**Relationships:** `fact_truck_movement` N:1 `{dim_gate, dim_commodity, dim_operation, dim_date,
dim_truck, dim_cargo}`; `fact_gate_hour` N:1 `{dim_gate, dim_commodity, dim_date}`. Two-fact model sharing
gate/commodity/date conformed dimensions.

**Time tables:** `dim_date` (calendar/fiscal) + `dim_hour` (0–23, peak flag). **SCD (🔵):** `dim_gate`
(capacity/lanes change on capex) and `dim_customer` (contract terms) are SCD2.

**⚠ Data-quality (🟢):** `gate_traffic.entry_date = +200000-…` → **must be repaired/derived** before this
fact can carry a time spine; until then, movement-level trend/forecast is impossible and only
`fact_gate_hour` (clean dates) supports time analysis.

---

## 5. Business Entities

| Entity | REUSE / ADD | Meaning | Evidence |
|---|---|---|---|
| **Truck / Vehicle** | ADD `truck` | The transport asset making a movement; the transactional actor. | 🟢 `truck_number` |
| **Cargo / Consignment** | ADD `cargo` | The load being moved (`cargo_id`), typed by `cargo_type`. | 🟢 |
| **Commodity** | ADD `commodity` | What is carried (Iron Ore, Machinery …); congestion/handling driver. | 🟢 `commodity` |
| **Gate** | ADD `gate` | The controlled entry/exit point; the capacity unit. | 🟢 `gate_used/Gate_No` |
| **Lane** | ADD (🔵) | Sub-unit of a gate (`Gate_Lanes`); finer capacity. | 🟢 `Gate_Lanes` |
| **Operation** | ADD `operation` | Loading/Unloading, Export/Import; process type. | 🟢 `operation_type/Operation` |
| **Storage Type / Area** | ADD (🔵) | Direct vs stored handling (`Storage_Type`). | 🟢 |
| **Customer** | REUSE `core/*` | Consignor/consignee (Tata Steel, FCI). | 🟢 `Customer` |
| **Driver** | ADD (🔵, implied) | Operates the truck; source of `driver_waiting_time`. | 🟢 (wait time) |
| **Terminal / Depot** | ADD `terminal` | The facility containing gates, weighbridge, tanks. | 🔵 |
| **Weighbridge** | ADD (🔵) | Weighs trucks → `load_weight_tons`. | 🔵 |
| **Hour / Day** | REUSE `core/time` | Time grain incl. peak-hour. | 🟢 `Date, Hour` |

---

## 6. KPI Library

*Formulae over 🟢 columns. Directions 🟢/🔵. **Thresholds 🔵/🟡 — indicative, NOT HPCL SLAs.***

| KPI | Formula | Meaning | Better | Typical threshold | Exec imp. | Ops imp. | Drill-downs | Related |
|---|---|---|---|---|---|---|---|---|
| **Truck Count / Throughput** | count movements (or Σ `Predicted_Truck_Count`) | Trucks processed per period | ↑ (to capacity) | vs plan 🟡 | ★★★★★ | ★★★★★ | Gate, Hour, Commodity | Tons, Utilization |
| **Tonnage Throughput** | Σ `load_weight_tons` / Σ `Declared_Qty_Tons` | Volume moved | ↑ | vs plan 🟡 | ★★★★★ | ★★★★ | Commodity, Gate, Customer | Truck Count |
| **Avg Dwell Time** | avg `dwell_time_minutes` | Time a truck spends inside | ↓ | ≤ 60–90 min 🔵 | ★★★ | ★★★★★ | Gate, Commodity, Operation | Turnaround, Wait |
| **Turnaround Time** | avg(`exit_time`−`entry_time`) | Gate-to-gate cycle time | ↓ | ≤ 2 hr SLA 🔵 | ★★★★ | ★★★★★ | Gate, Hour | Dwell, Wait |
| **Driver Waiting Time** | avg `driver_waiting_time` | Queue time before service (demurrage risk) | ↓ | ≤ 30 min 🟡 | ★★★ | ★★★★★ | Gate, Hour | Congestion |
| **Gate Utilization %** | avg `Gate_Utilization` (or trucks ÷ `Gate_Capacity`) | Capacity used vs available | ↑ to ~85% 🔵 | 60–85% band 🔵 | ★★★★ | ★★★★★ | Gate, Hour | Congestion, Capacity |
| **Congestion Index** | avg `Congestion_Index` | Load-vs-capacity stress | ↓ | < 1.0 🔵 | ★★★ | ★★★★★ | Gate, Hour, Commodity | Utilization, Wait |
| **Capacity Headroom** | `Gate_Capacity` − throughput | Spare trucks/hr | context | > 0 🔵 | ★★★ | ★★★★ | Gate, Hour | Utilization |
| **SLA Breach Rate %** | share(turnaround > SLA) | Movements missing turnaround target | ↓ | < 5% 🟡 | ★★★★ | ★★★★★ | Gate, Commodity | Turnaround |
| **Peak-Hour Share %** | throughput at `Peak_Hour_Flag=1` ÷ total | Demand concentration in peaks | context | — | ★★★ | ★★★★ | Gate, Hour | Congestion |
| **Load Efficiency (tons/truck)** | Σ`load_weight_tons` ÷ trucks | Fill/utilisation of each truck | ↑ | vs `Truck_Capacity_Tons` 🔵 | ★★ | ★★★ | Commodity, Customer | Tonnage |
| **Forecast Accuracy** | 1 − |actual − `Predicted_Truck_Count|÷actual | Planning reliability | ↑ | ≥ 85% 🟡 | ★★★ | ★★★ | Gate, Day | Truck Count |

---

## 7. Measures (aggregation semantics)

| Measure | Aggregation | Unit | Notes |
|---|---|---|---|
| `load_weight_tons` | **sum** (additive) | tons | 🟢 |
| `Declared_Qty_Tons` | **sum** (additive) | tons | planned tonnage; 🟢 |
| `Predicted_Truck_Count` | **sum** (additive) | count | forecast; 🟢 |
| truck movements (`traffic_id`) | **count** (additive) | count | throughput; 🟢 |
| `dwell_time_minutes` | **average** (non-additive) | minutes | never sum; 🟢 |
| `driver_waiting_time` | **average** (non-additive) | minutes | non-additive; 🟢 |
| `turnaround_minutes` (derived) | **average** | minutes | exit−entry; 🔵 |
| `Gate_Utilization` | **average** (non-additive) | percent/ratio | capacity ratio; 🟢 |
| `Congestion_Index` | **average** (non-additive) | index | 🟢 |
| `Gate_Capacity_Trucks_Per_Hour` | **snapshot** (attribute) | trucks/hr | capacity constant per gate-hour; do not sum; 🟢 |
| `Truck_Capacity_Tons` | **snapshot** (attribute) | tons | per-truck capacity; 🟢 |
| Tons/truck, SLA-breach %, headroom, forecast-accuracy | **derived** (non-additive) | — | compute from base aggregates; 🔵 |

---

## 8. Dimensions

Time (day▸month; **Hour**-of-day + `Peak_Hour_Flag`) 🟢 core/time · Gate (▸Lane) 🟢 · Commodity (▸cargo_type
/Dry_Cargo_Type) 🟢 · Operation (Loading/Unloading; Export/Import) 🟢 · Customer 🟢 · Storage Type 🟢 ·
Truck 🟢 · Traffic Level (Low/Med/High) 🟢 · Terminal/Depot 🔵 (single-terminal in data → 🟡).

---

## 9. Business Relationships (map)

```
Truck Arrival ──(driver_waiting_time)──▶ Gate Entry ──▶ Loading ──(dwell_time)──▶ Gate Exit
Throughput (trucks, tons) ──vs──▶ Gate Capacity  ⇒  Gate Utilization
Peak Hour ──raises──▶ Throughput ──exceeds──▶ Capacity ⇒ Congestion Index ──raises──▶ Driver Wait & Dwell
Congestion / long Turnaround ──causes──▶ SLA Breach
Commodity / Operation type ──modulates──▶ Dwell & Handling time
Load Efficiency (tons/truck) ──drives──▶ Tonnage Throughput at fixed truck count
Gate ─1:N─ Lane ;  Movement ─N:1─ {Gate, Commodity, Operation, Customer, Truck, Date, Hour}
Fact_gate_hour ─N:1─ {Gate, Commodity, Date}
```
*REUSE from generic/logistics: `throughput_volume` (fallback). ADD all gate/dwell/congestion/capacity
edges (the causal chain throughput→utilisation→congestion→wait→SLA).*

---

## 10. Executive Questions (≥50, grouped)

**Growth / Volume (1–8):** 1 Is throughput (trucks & tons) growing? 2 Which commodities grow fastest? 3
Export vs Import balance trend? 4 Which customers drive volume growth? 5 Tonnage vs truck-count divergence
(bigger loads vs more trucks)? 6 Forecast throughput next period (`Predicted_Truck_Count`)? 7 Seasonal/
day-of-week volume pattern? 8 Is growth outpacing capacity?

**Operations (9–20):** 9 Which gates have the worst dwell/turnaround? 10 Avg turnaround and its trend? 11
Where/when does congestion peak (Gate×Hour)? 12 Which commodities cause the longest handling? 13 Load
efficiency (tons/truck) by commodity/customer? 14 Peak-hour share of throughput per gate? 15 Which lanes
are over/under-used? 16 Weighbridge/loading bottleneck signatures? 17 Idle capacity by gate-hour? 18
Forecast accuracy by gate? 19 Which movements missed SLA and why? 20 Where would slot-booking cut queues?

**Risk (21–29):** 21 Where does congestion breach safe limits? 22 SLA-breach rate and its concentration?
23 Demurrage exposure from driver-wait (₹, 🔵)? 24 Single-gate dependency / failure risk? 25 Commodities
with volatile, unpredictable arrivals? 26 Capacity saturation risk (utilisation > 85–90%)? 27 Data-quality
risk (e.g. corrupt timestamps — 🟢 real)? 28 Customer concentration (top customers = N% of throughput)? 29
Peak-hour overload risk vs staffing?

**Finance / Cost (30–36):** 30 Estimated demurrage cost from waiting (🔵)? 31 Cost of idle capacity? 32
Overtime cost driven by peak congestion (🟡)? 33 Handling cost per ton by commodity (🔵)? 34 Capex
justification: does utilisation warrant a new gate/lane? 35 Throughput per gate (asset productivity)? 36
Cost-to-serve per truck (🔵)?

**Capacity (37–45):** 37 Gate utilisation vs capacity by hour? 38 Where is headroom wasted? 39 Which gate
needs another lane? 40 Peak-hour capacity gap (demand − capacity)? 41 Would off-peak slotting remove the
bottleneck without capex? 42 Optimal gate×commodity assignment? 43 Truck-capacity utilisation (fill rate)?
44 Forecast-driven lane staffing plan? 45 Congestion elasticity to +1 lane?

**Customer / Commodity (46–53):** 46 Throughput & dwell by customer? 47 Which customers cause most
congestion? 48 Commodity mix trend? 49 Export/Import split by customer? 50 Storage-type (Direct vs stored)
impact on dwell? 51 SLA performance by customer (contractual, 🔵)? 52 Which customers to prioritise/slot?
53 Load-efficiency improvement opportunities by customer?

---

## 11. Executive Decisions (common)

Add a gate / add lanes at the saturated gate 🟢 · Reduce driver waiting time (slot-booking / appointment
system) 🟢 · Shift high-dwell commodities to off-peak 🟢 · Re-balance gate×commodity assignment 🔵 ·
Increase load efficiency (fewer, fuller trucks) 🔵 · Set & enforce turnaround SLA 🔵 · Prioritise
strategic customers for slotting 🔵 · Staff lanes to forecast (`Predicted_Truck_Count`) 🟢 · Invest in
weighbridge/automation to cut dwell 🔵 · Fix the corrupt-timestamp data pipeline 🟢 · Defer capex where
utilisation < threshold 🔵.

---

## 12. Dashboard Blueprint (executive)

- **Hero KPIs:** Truck Count (throughput) · Tonnage · Avg Turnaround · Gate Utilization % · Congestion Index.
- **Charts:** Throughput trend + forecast (from `Future_Truck`) · **Gate × Hour congestion heatmap** ·
  Dwell/turnaround distribution (box) · Commodity/customer mix · Utilisation vs capacity bullet per gate ·
  SLA-breach trend.
- **Tables:** Gate leaderboard (utilisation, dwell, congestion) · SLA-breach list · Top customers by
  throughput.
- **Filters:** Date · Hour / Peak-flag · Gate · Commodity · Operation (Export/Import) · Customer · Traffic
  level.
- **Maps:** terminal yard/gate layout schematic coloured by congestion (🟣 — needs a yard map, not in data).
- **Drill-downs:** Gate ▸ Hour ▸ Commodity ▸ Movement; Customer ▸ Commodity; Congestion ▸ Gate ▸ Hour.
- **⚠ (🟢):** use `Future_Truck_Forecast` (clean dates) for any time-series tile; `gate_traffic` supports
  only non-temporal cuts (by gate/commodity/dwell) until its dates are fixed.

---

## 13. Executive Memo Blueprint (weekly)

Priority order: **1** Throughput summary (trucks & tons vs plan). **2** Bottleneck analysis (worst
gate×hour, dwell/turnaround). **3** Congestion & SLA risk (breach rate, driver-wait/demurrage). **4**
Capacity posture (utilisation vs headroom; capex signal). **5** Commodity/customer concentration. **6**
Forecast & next-period staffing. **7** Decision required + expected outcome. **8** Supporting evidence
(figures traced to the movement/gate-hour facts). *(Reuses the existing memo section framework — 🟢.)*

---

## 14. Executive Presentation Blueprint (board)

Opening → throughput headline (trucks/tons moved) · Situation → utilisation vs capacity across gates ·
Complication → peak-hour congestion / SLA breach / demurrage · Evidence → Gate×Hour heatmap + commodity/
customer concentration · Decision → slot management now, add a lane at Gate-X (capex) · Roadmap →
30/60/90-day (appointment system → off-peak shift → capacity) · Forecast → next-period truck-count with
confidence. *(Maps onto the existing StoryPlan arc — 🟢.)*

---

## 15. SQL Pattern Library (illustrative)

- **Throughput by gate:** `SELECT gate_id, COUNT(*) trucks, SUM(load_weight_tons) tons FROM fact_truck_movement GROUP BY 1`
- **Congestion heatmap:** `SELECT gate_id, hour, AVG(congestion_index) FROM fact_gate_hour GROUP BY 1,2`
- **Avg turnaround / dwell:** `SELECT gate_id, AVG(dwell_time_minutes), AVG(driver_waiting_time) FROM fact_truck_movement GROUP BY 1`
- **Gate utilisation vs capacity:** `SELECT gate_id, hour, AVG(gate_utilization), AVG(gate_capacity_trucks_per_hour) FROM fact_gate_hour GROUP BY 1,2`
- **SLA breach rate:** `AVG(CASE WHEN (exit-entry) > sla THEN 1 ELSE 0 END)` by gate.
- **Peak-hour share:** `SUM(throughput) FILTER(peak_hour_flag=1) / SUM(throughput)` by gate.
- **Capacity headroom:** `AVG(gate_capacity_trucks_per_hour - predicted_truck_count)` by gate-hour.
- **Load efficiency:** `SUM(load_weight_tons)/COUNT(*)` vs `AVG(truck_capacity_tons)`.
- **Customer concentration:** throughput by `customer` ÷ window total.

---

## 16. Visualization Library (KPI → ideal viz)

Throughput → **line + forecast band** · Gate utilisation → **bullet vs capacity** · Congestion → **Gate×Hour
heatmap** · Dwell/Turnaround → **box/violin + SLA line** · Driver wait → **histogram / trend** · Capacity
headroom → **stacked bar (used vs spare)** · Commodity/customer mix → **100% stacked / treemap** · SLA
breach → **KPI tile + trend** · Peak-hour share → **hour-of-day bar** · Load efficiency → **scatter (load vs
capacity)** · Forecast accuracy → **actual-vs-predicted line**.

---

## 17. Enterprise Knowledge Pack Specification (`organizations/hpcl/terminal`)

**Design rule:** `inherits: ["core/time","core/geography","core/finance"]`; **REUSE `throughput_volume`
from generic/logistics** via org→generic fallback; **ADD** the gate-ops concepts below. Every
`concept_role` is a valid `ConceptRole` (🟢 guardian). ⚠ The enum has **no `capacity`, `cycle_time`,
`congestion`, or `reliability` role**, so several concepts use the **closest** legal role and are flagged.

**Concepts — REUSE:** `throughput_volume` (generic/logistics, role `throughput`) ← maps tons/trucks ·
`transit_time` (role `tenure`) as the template for duration metrics · `region/city` (core/geography) ·
`period`, hour (core/time) · currency/cost (core/finance) for demurrage.

**Concepts — ADD:**

| id | name | aliases | role (valid) | agg | unit | polarity | note |
|---|---|---|---|---|---|---|---|
| `truck_count` | Truck Count | `trucks, truck_count, predicted_truck_count, movements, vehicles` | `throughput` | sum/count | count | higher(to cap) | primary throughput |
| `tonnage` | Tonnage | `load_weight_tons, declared_qty_tons, tons, tonnage` | `quantity` | sum | tons | higher | volume moved |
| `dwell_time` | Dwell Time | `dwell, dwell_time_minutes, time_in_terminal` | `tenure` | avg | minutes | lower | duration; ↓ good |
| `turnaround_time` | Turnaround | `turnaround, gate_to_gate, cycle_time` | `tenure` | avg | minutes | lower | exit−entry |
| `driver_wait` | Driver Wait | `driver_waiting_time, queue_time, wait_time` | `tenure` | avg | minutes | lower | demurrage risk |
| `gate_utilization` | Gate Utilization | `gate_utilization, utilisation, capacity_used` | `utilization` | avg | percent | higher(to cap) | vs capacity |
| `congestion_index` | Congestion | `congestion, congestion_index, traffic_level` | `utilization` | avg | index | lower | ⚠ no `risk` role (🟡) |
| `gate_capacity` | Gate Capacity | `gate_capacity_trucks_per_hour, capacity, throughput_capacity` | `throughput` | snapshot | trucks/hr | context | ⚠ capacity-as-throughput proxy (🟡) |
| `load_efficiency` | Load Efficiency | `tons_per_truck, fill_rate, truck_capacity_tons` | `utilization` | avg(ratio) | ratio | higher | fill vs capacity |
| `gate` | Gate | `gate, gate_no, gate_used, lane` | `category` | none | — | neutral | the capacity unit |
| `commodity` | Commodity | `commodity, cargo, cargo_type, dry_cargo_type` | `category` | none | — | neutral | handling driver |
| `operation_type` | Operation | `operation, operation_type, loading, unloading, export, import` | `status` | none | — | neutral | process type |
| `sla_breach` | SLA Breach | `sla_breach, breach, over_sla` | `outcome` | avg→rate | 0/1 | lower | turnaround > SLA |

> ⚠️ **Honesty note (🟡):** `congestion→utilization`, `gate_capacity→throughput`, `dwell/turnaround/
> driver_wait→tenure` are **closest legal fits**, not exact. **Recommendation (🟣):** accept these bridges
> for now, or propose (separately) adding `capacity`/`cycle_time`/`risk` roles to the enum. Do **not**
> invent roles in the pack — the validator rejects them.

**KPIs (kpis.json):** `truck_throughput` (higher, number), `tonnage` (higher, number), `avg_dwell`
(lower, number/min), `turnaround` (lower, min), `driver_wait` (lower, min), `gate_utilization` (higher-
to-cap, percent), `congestion` (lower, index), `sla_breach_rate` (lower, percent), `capacity_headroom`
(context, number), `load_efficiency` (higher, ratio) — each with `direction`, `format`,
`related_dimensions`.

**Dimensions (dimensions.json):** `gate` (hierarchy gate▸lane), `commodity` (▸cargo_type), `operation`,
`customer`, `hour` (▸peak_flag), `date` (▸month), `traffic_level`.

**Relationships (relationships.json):** truck_count→gate_utilization (drives), peak_hour→congestion
(drives), congestion→driver_wait (drives), congestion→dwell_time (drives), turnaround>SLA→sla_breach
(drives), load_efficiency→tonnage (drives), gate_utilization vs gate_capacity (bounded_by),
commodity→dwell_time (modulates).

**Narratives (narratives.json):** subject_singular "the terminal", subject_plural "gates and commodities",
metric_noun "throughput", actor_terms ["gates","commodities","customers","hours"]; motifs: "peak-hour
bottleneck", "capacity vs demand", "SLA breach", "demurrage from queueing".

**Business rules (business_rules.json):** `0 ≤ gate_utilization ≤ 1.2` (warning; >1 = over-capacity),
`dwell_time_minutes ≥ 0` (error), `driver_waiting_time ≥ 0` (error), `load_weight_tons ≤
truck_capacity_tons` (warning — overload), `predicted_truck_count ≥ 0` (error), `entry_date within
[plausible calendar]` (**error — catches the `+200000` corruption**, 🟢).

**Glossary (glossary.json):** Dwell Time, Turnaround, Demurrage, Gate Utilization, Congestion Index,
Weighbridge, Break Bulk / Dry Bulk, TAS (Terminal Automation System), Slot Booking, Peak Hour, Load
Factor, Yard.

**Validation rules (🟢 pack-gate):** concept_role ∈ ConceptRole; unique aliases across inheritance; KPI
directions present; relationship endpoints resolve; `entry_date` plausibility rule present;
`_meta.status="approved"` before load.

---

## 18. Future HPCL Mapping

*All 🟡/🔵 unless marked. **No HPCL-specific table/field names asserted.***

| Model element | Likely real source | Mapping note | Tag |
|---|---|---|---|
| `fact_truck_movement` grain | Terminal Automation System + weighbridge + access control | one row/movement → matches `gate_traffic` grain | 🟢 grain / 🔵 source |
| `fact_gate_hour` grain | planning / yard-management + this platform's forecast | Gate×Commodity×Hour → matches `Future_Truck` | 🟢 grain / 🔵 source |
| `dim_gate` (SCD2) | terminal master (TAS) | lanes/capacity effective-dated | 🔵 |
| `load_weight_tons` | weighbridge | → `tonnage` | 🔵 |
| `dwell`/entry/exit | TAS gate events / RFID-ANPR | → `dwell_time`, `turnaround_time`; **fix timestamp corruption first** | 🟢 issue / 🔵 source |
| `gate_utilization`, `congestion` | planning layer / this platform | → `gate_utilization`, `congestion_index` | 🟢 |
| Demurrage cost | SAP TM / FICO | join cost to `driver_wait` for ₹ exposure | 🔵 |
| Existing **Power BI / Excel** terminal reports | BI layer | diff their KPI definitions against §6 before pack sign-off | 🟣 |
| **Data dictionary** (terminal MDM) | authoritative aliases | feed `synonyms.json` | 🟣 |

**Onboarding path (🟣):** run **Knowledge Acquisition Engine (Phase 50)** on a real terminal schema/DDL →
draft `organizations/hpcl/terminal` pack → business review vs this spec → validate (incl. the timestamp
rule) → approve → publish.

---

### Cross-references
Builds on **Phase 51A HPCL Domain Audit** (dataset evidence, incl. the `gate_traffic` timestamp defect)
and **Phase 51A Enterprise Domain Audit** (platform limits). Companion: **Phase 51B HPCL Retail Domain
Spec**. Reuses/extends the existing thin `generic/logistics` pack rather than duplicating it. No code or
platform behaviour was changed.
