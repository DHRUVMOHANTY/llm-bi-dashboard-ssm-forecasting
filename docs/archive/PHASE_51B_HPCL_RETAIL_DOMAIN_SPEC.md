# Phase 51B — Canonical Enterprise Domain Specification: **HPCL Retail (Fuel-Station Retail)**

> Permanent business reference for HPCL Retail. Consumed by future Knowledge Packs, Governance,
> NarrativeGraph, Dashboard generation and StoryPlan. **Documentation only** — no runtime code, Semantic
> Parser, or EKL was modified in producing it.

### Evidence legend (applied throughout)
- 🟢 **Verified** — grounded in a real dataset column in `Downloads/` **or** in existing platform code/packs.
- 🔵 **Industry Standard** — standard downstream fuel-retail practice (public domain), not HPCL-specific.
- 🟡 **Assumption** — reasonable enterprise inference; **not** confirmed for HPCL.
- 🟣 **Recommendation** — proposed to author/build.

**Primary evidence dataset (🟢):** `hpcl_retail_sales_huge.csv` (29,200 rows). Columns:
`Date, Region, City, Fuel_Type, Station_ID, Sales_Liters, Revenue_INR, Customers, Profit_Margin,
Temperature, Marketing_Spend, Employee_Count, Customer_Satisfaction, Downtime_Minutes,
Digital_Payments_Percent, Loyalty_Members, Campaign, Anomaly_Flag`. (Small sample twin:
`hpcl_retail_sales.csv`, 28 rows.)

### ⚠️ Unification statement (read first — "don't duplicate")
The platform **already ships** `knowledge/organizations/generic/retail/` (full 9-file pack) which
inherits `core/{time, geography, finance, products, people}`. It already defines: **revenue, cost,
gross_profit, gross_margin** (via `core/finance`), **region/state/city** (via `core/geography`),
**product/SKU** (via `core/products`), **period/fiscal calendar** (via `core/time`), and retail concepts
**units_sold, discount, outlet, footfall, sell_through, inventory_on_hand**. HPCL Retail is therefore a
**business-unit specialisation `organizations/hpcl/retail`** that **inherits the generic retail pack and
core modules, and adds ONLY fuel-specific concepts**. Every section below marks **REUSE** (already exists
— do not redefine) vs **ADD** (new, fuel-specific). This is a specification, not a second retail system.

---

## 1. Business Overview

- **Purpose (🔵):** operate a downstream network of retail fuel outlets (petrol pumps / "retail
  outlets" / ROs) that dispense motor fuels and ancillary products to end customers, converting bulk
  product from terminals into retail revenue and margin.
- **Business model (🔵):** high-volume, low-percentage-margin sale of a near-commodity (Petrol/Diesel)
  where price is largely regulated/benchmarked, so **volume, throughput per outlet, and cost discipline**
  — not unit price — drive profit. Revenue = Σ(litres × price); non-fuel (lubes, convenience, loyalty)
  lifts blended margin.
- **Revenue drivers (🟢 from data):** `Sales_Liters` (volume), `Revenue_INR`, `Customers` (footfall→
  conversion), `Fuel_Type` mix, `Marketing_Spend`/`Campaign` (demand generation), `Loyalty_Members`
  (repeat visits), station network density (`Station_ID` count), and exogenous `Temperature`/season.
- **Cost drivers (🟢/🔵):** cost of product (COGS — 🔵 not in dataset), `Marketing_Spend`,
  `Employee_Count` (labour), `Downtime_Minutes` (lost-sales cost), logistics/freight to outlet (🔵),
  card/`Digital_Payments_Percent` MDR fees (🟡).
- **Operational objectives (🔵):** maximise pump uptime, keep dispensing accurate/compliant, reduce
  dry-outs/stock-outs, raise digital-payment and loyalty adoption, maintain customer satisfaction/CSAT.
- **Executive objectives (🔵):** grow market share (volume) region by region; protect blended margin;
  optimise marketing ROI; identify and fix underperforming/anomalous outlets; forecast demand for
  supply planning.

---

## 2. Business Process (operational workflow)

**Downstream fuel flow (🔵 industry standard):**

```
Refinery / Product Sourcing
        ↓
Terminal / Depot (storage)         ← see the Terminal Logistics spec
        ↓
Tank-Truck Dispatch (secondary logistics)
        ↓
Retail Outlet — Underground Tank
        ↓
Dispensing Unit (Pump / Nozzle)
        ↓
Customer (vehicle) → Payment (cash / card / digital / loyalty)
        ↓
Day-end Reconciliation (dip vs meter vs sales) → Settlement
```

**Retail-outlet daily cycle (🔵):** opening tank dip → receive tank-truck (if scheduled) → dispense
across shifts → record meter/nozzle sales → collect payments (`Digital_Payments_Percent`) → closing dip
→ reconcile (physical vs book, flag `Anomaly_Flag`) → report `Sales_Liters`/`Revenue_INR`/`Customers`.
The `hpcl_retail_sales` grain (🟢) is **one row per Station × Fuel_Type × Day** — the reconciled daily
sales record, i.e. the natural **fact grain**.

---

## 3. Enterprise Systems (what typically owns the data)

*All 🔵 Industry Standard / 🟡 Assumption — HPCL's actual stack is **not** claimed here.*

| System | Owns (typical) | Tag |
|---|---|---|
| **SAP IS-Oil (Downstream)** | oil-specific pricing, HPM (Hydrocarbon Product Mgmt), excise/duty, base-product movements | 🔵 |
| **SAP SD** | retail sales orders, billing, pricing conditions, customer master | 🔵 |
| **SAP MM** | product/material master, stock at outlet/depot, procurement of non-fuel | 🔵 |
| **SAP FICO** | revenue, COGS, margin, settlement, dealer accounting | 🔵 |
| **SAP PM / IBM Maximo** | pump/DU maintenance, downtime (`Downtime_Minutes`), asset register | 🔵 |
| **Automation / Forecourt Controller (POS + ATG)** | pump meter reads, nozzle transactions, tank gauging (dips), `Sales_Liters` | 🔵 |
| **Payment / Digital wallet (e.g. HP Pay-type app)** | `Digital_Payments_Percent`, card/UPI settlement | 🟡 |
| **Loyalty / CRM** | `Loyalty_Members`, enrolment, redemption, `Customer_Satisfaction`, campaigns | 🔵 |
| **Marketing / Campaign mgmt** | `Campaign`, `Marketing_Spend`, offer calendar | 🔵 |
| **Power BI / Tableau** | executive reporting layer over the above | 🔵 |
| **Weather feed (external)** | `Temperature` and demand-driver context | 🟢 (column present) |

**What each contributes to *this* model:** the reconciled daily fact (`Sales_Liters`, `Revenue_INR`,
`Customers`) originates in **Forecourt automation + SAP SD/FICO**; `Downtime_Minutes` from **PM/Maximo**;
`Loyalty_Members`/`Customer_Satisfaction`/`Campaign` from **CRM/Marketing**; `Digital_Payments_Percent`
from **payments**; geography/station master from **SAP MM/SD master data**.

---

## 4. Typical Database Model (realistic enterprise design)

*Structure 🔵/🟡 (industry-standard star schema); the **grain and columns of `fact_retail_sales` are
🟢** (mirror the dataset). Table/PK/FK **names are illustrative, not HPCL's actual schema**.*

**Fact tables**
- `fact_retail_sales` (🟢 grain = Station × Fuel × Day) — PK `(station_id, fuel_type_id, date_id)`;
  measures `sales_liters, revenue_inr, customers, profit_margin, marketing_spend, employee_count,
  customer_satisfaction, downtime_minutes, digital_payments_percent, loyalty_members, temperature,
  anomaly_flag`. FKs → `dim_station, dim_fuel_type, dim_date, dim_campaign`.
- `fact_tank_inventory` (🔵/🟣, snapshot) — daily opening/closing dip per tank (semi-additive).

**Dimension tables**
- `dim_station` (PK `station_id` = `HP###`) → FK `region_id`, `city_id`; attrs dealer, format, commission
  type. **Slowly Changing Dimension Type 2 (🔵)** — dealer/commission/format change over time.
- `dim_fuel_type` (PK `fuel_type_id`) — Petrol/Diesel/Premium/CNG.
- `dim_geography` (region → state → city) — **from `core/geography` (🟢 exists)**. SCD1/2.
- `dim_campaign` (PK `campaign_id`) — name, offer type, start/end (SCD2).
- `dim_date` (PK `date_id`) — **from `core/time` (🟢 exists)**: day/month/quarter/fiscal-year, season.
- `dim_dealer`, `dim_product_nonfuel` (🔵/🟣 — lubes/convenience, not in current data).

**Relationships:** `fact_retail_sales` N:1 each of `dim_station, dim_fuel_type, dim_date, dim_campaign`;
`dim_station` N:1 `dim_geography`. Clean single-fact star — the platform's grain-intelligence handles
this well (🟢 verified on the analogous `perfect_demo`/northwind runs).

**Time tables:** `dim_date` (calendar + fiscal + season). **SCD note (🔵):** treat `dim_station`,
`dim_dealer`, `dim_campaign` as SCD2 (effective-dated) so historical margin/volume attributes are correct.

---

## 5. Business Entities

| Entity | REUSE / ADD | Meaning | Evidence |
|---|---|---|---|
| **Retail Outlet / Station** | REUSE `outlet` (add aliases `station`, `Station_ID`, `HP###`, `RO`) | A dispensing point of sale; the network unit and primary operating asset. | 🟢 `Station_ID` |
| **Region / State / City** | REUSE `core/geography` | Geographic hierarchy for slicing performance. | 🟢 `Region, City` |
| **Fuel Product / Fuel Type** | ADD `fuel_type` | The dispensed product (Petrol/Diesel/Premium/CNG); drives margin mix. | 🟢 `Fuel_Type` |
| **Tank** | ADD (🔵, not in data) | Underground storage at outlet; governs dip/stock/dry-out. | 🔵 |
| **Pump / Dispensing Unit / Nozzle** | ADD (🔵) | The dispensing asset; source of `Downtime_Minutes`. | 🔵 |
| **Customer (aggregate)** | REUSE `core/people` (footfall) | Vehicles/persons served; counted, not individually identified in data. | 🟢 `Customers` |
| **Loyalty Member** | ADD `loyalty_member` | Enrolled repeat customer; retention signal. | 🟢 `Loyalty_Members` |
| **Campaign** | ADD `campaign` | A marketing offer/period; demand generator. | 🟢 `Campaign` |
| **Employee** | REUSE `core/people` | Forecourt staff; labour input (`Employee_Count`). | 🟢 `Employee_Count` |
| **Day / Period** | REUSE `core/time` | Reporting calendar. | 🟢 `Date` |
| **Dealer** | ADD (🟡/🔵) | Franchisee operating the outlet (COCO/DODO/CODO models). | 🔵 |

---

## 6. KPI Library

*Formulae over the 🟢 dataset columns. Directions 🟢 (data-evident) or 🔵. **Thresholds are
🔵 Industry-Standard / 🟡 Assumption — indicative, NOT HPCL targets.***

| KPI | Formula | Meaning | Better | Typical threshold | Exec imp. | Ops imp. | Drill-downs | Related |
|---|---|---|---|---|---|---|---|---|
| **Revenue (₹)** | Σ `Revenue_INR` | Top-line sales value | ↑ | growth ≥ market 🟡 | ★★★★★ | ★★★ | Region▸City▸Station, Fuel, Campaign | Sales Liters, Realisation |
| **Sales Volume (L)** | Σ `Sales_Liters` | Litres dispensed; the true operational scale | ↑ | ↑ YoY 🟡 | ★★★★★ | ★★★★ | Station, Fuel, Day | Revenue, Realisation |
| **Realisation (₹/L)** | Σ`Revenue_INR` / Σ`Sales_Liters` | Effective price per litre — separates price from volume | ↑ (context) | fuel-price benchmarked 🔵 | ★★★★ | ★★ | Fuel, Region | Revenue, Margin |
| **Profit Margin %** | avg `Profit_Margin` | Blended margin per outlet/fuel | ↑ | Petrol > Diesel 🔵 | ★★★★★ | ★★★ | Fuel, Station, Campaign | Realisation, Marketing ROI |
| **Customers (footfall)** | Σ `Customers` | Transactions/vehicles served | ↑ | — | ★★★ | ★★★★ | Station, Day, Campaign | Revenue/Customer |
| **Revenue per Customer (ARPC)** | Revenue / Customers | Basket value per visit | ↑ | 🟡 | ★★★ | ★★ | Fuel, Loyalty | Loyalty, ARPC |
| **Marketing ROI** | Δ Revenue / `Marketing_Spend` | Return on promo spend | ↑ | > 1.0 🔵 | ★★★★ | ★★ | Campaign, Region | Campaign, Revenue |
| **Station Uptime %** | 1 − `Downtime_Minutes`/1440 | Availability of the outlet/pumps | ↑ | ≥ 98% 🔵 | ★★★ | ★★★★★ | Station, Day | Lost-sales, CSAT |
| **Downtime (min)** | Σ `Downtime_Minutes` | Minutes of outage | ↓ | ≈ 0 🔵 | ★★★ | ★★★★★ | Station, cause | Uptime, Revenue |
| **Customer Satisfaction (CSAT)** | avg `Customer_Satisfaction` | Service-quality score (≈1–5) | ↑ | ≥ 4.2 🟡 | ★★★ | ★★★★ | Station, Region | Uptime, Loyalty |
| **Digital Payments %** | avg `Digital_Payments_Percent` | Cashless adoption | ↑ | ↑ trend 🔵 | ★★★ | ★★★ | Station, Region | ARPC |
| **Loyalty Penetration %** | `Loyalty_Members` / Customers | Repeat-customer share | ↑ | ↑ trend 🟡 | ★★★★ | ★★★ | Station, Campaign | ARPC, retention |
| **Fuel Mix %** | Σ`Sales_Liters` by Fuel / total | Product mix (Petrol vs Diesel…) | context | — | ★★★ | ★★★ | Region, Station | Margin |
| **Sales per Employee** | Revenue / `Employee_Count` | Labour productivity | ↑ | 🟡 | ★★ | ★★★ | Station | Uptime |
| **Anomaly Rate %** | mean `Anomaly_Flag` | Share of reconciliations flagged | ↓ | ≈ 0 🔵 | ★★ | ★★★★★ | Station, Day | Downtime, Margin |

---

## 7. Measures (aggregation semantics)

| Measure | Aggregation | Unit | Notes |
|---|---|---|---|
| `Sales_Liters` | **sum** (additive) | litres | true operational scale; 🟢 |
| `Revenue_INR` | **sum** (additive) | currency ₹ | core/finance revenue; 🟢 |
| `Customers` | **sum / count** (additive) | count | footfall; 🟢 |
| `Marketing_Spend` | **sum** (additive) | currency ₹ | cost; 🟢 |
| `Employee_Count` | **snapshot avg** (semi-additive) | count | headcount — do NOT sum across days; 🟢/🔵 |
| `Loyalty_Members` | **snapshot** (semi-additive) | count | cumulative membership — latest, not Σ over time; 🟢/🔵 |
| `Profit_Margin` | **average** | percent | never sum a %; weight by revenue for blended; 🟢 |
| `Customer_Satisfaction` | **average** | score (1–5) | non-additive; 🟢 |
| `Digital_Payments_Percent` | **average** | percent | non-additive rate; 🟢 |
| `Downtime_Minutes` | **sum** (additive) | minutes | additive within/ across days; 🟢 |
| `Temperature` | **average** | °C | exogenous driver, non-additive; 🟢 |
| `Anomaly_Flag` | **average → rate** | 0/1 → % | boolean flag → anomaly rate; 🟢 |
| Realisation ₹/L, ARPC, Uptime %, Marketing ROI, Fuel Mix % | **derived ratios** (non-additive) | — | compute from base sums, never store as sums; 🔵 |

---

## 8. Dimensions

Time (day▸month▸quarter▸fiscal-year, season) 🟢 core/time · Region▸State▸City 🟢 core/geography ·
Station (`HP###`) 🟢 · Fuel Type (Petrol/Diesel/Premium/CNG) 🟢 · Campaign 🟢 · Anomaly Flag (0/1) 🟢 ·
Temperature band (derived) 🟡 · Dealer / Outlet-format (COCO/DODO) 🔵 (not in data) · Payment-mode 🟡.

---

## 9. Business Relationships (map)

```
Footfall (Customers) ──drives──▶ Sales Volume (L) ──drives──▶ Revenue (₹)
Realisation (₹/L)    ──scales──▶ Revenue
Marketing Spend/Campaign ──drives──▶ Footfall & Volume   (Marketing ROI = Δrev/spend)
Fuel Mix ──shifts──▶ Blended Margin %
Downtime ──reduces──▶ Uptime ──reduces──▶ Volume/Revenue (lost sales)  ──worsens──▶ CSAT
Loyalty Members ──drives──▶ Repeat Footfall & ARPC
Anomaly Flag ──signals──▶ reconciliation/margin risk
Temperature/Season ──modulates──▶ Volume (exogenous)
Station ─N:1─ Region ─N:1─ State/City   (geo hierarchy)
Fact(Station×Fuel×Day) ─N:1─ {Station, Fuel Type, Date, Campaign}
```
*Reuses existing retail relationships (footfall→units→revenue, discount→revenue) from
`generic/retail/relationships.json` (🟢); adds fuel-specific edges (realisation, downtime→uptime→sales,
fuel-mix→margin, temperature→volume).*

---

## 10. Executive Questions (≥50, grouped)

**Growth (1–9):** 1 Is revenue growing volume-led or price-led (₹/L)? 2 Which regions grow above/below
network? 3 Which stations are top/bottom decile by volume growth? 4 Petrol vs Diesel growth divergence?
5 New-outlet ramp vs mature-outlet same-store growth? 6 Which cities are under-penetrated? 7 Is loyalty
driving incremental volume? 8 Seasonality-adjusted growth trend? 9 Market-share direction by region (🟡
needs external benchmark)?

**Operations (10–19):** 10 Which stations have the worst uptime? 11 Total downtime minutes and trend?
12 Downtime root-cause mix (pump vs power vs stock-out 🔵)? 13 Which stations flag anomalies most? 14
Dry-out / stock-out incidence (🔵)? 15 Sales-per-employee outliers? 16 CSAT laggards? 17 Reconciliation
variance hotspots? 18 Uptime vs CSAT correlation? 19 Which stations need intervention this week?

**Risk (20–27):** 20 Where is margin compressing fastest? 21 Anomaly-rate spikes (leakage/theft 🔵)? 22
Over-reliance on a few high-volume stations (concentration)? 23 Stations with declining volume AND
margin? 24 Downtime-driven lost-sales exposure (₹)? 25 Loyalty churn signal (🟡)? 26 Campaigns with
negative ROI? 27 Data-quality/anomaly clusters undermining reporting?

**Finance (28–35):** 28 Blended margin % trend? 29 Realisation vs benchmark price (🔵)? 30 Marketing
spend as % of revenue? 31 Cost-to-serve per litre (🔵, needs COGS)? 32 Revenue per customer trend? 33
Contribution by fuel type? 34 Region P&L ranking? 35 Marketing ROI by campaign?

**Marketing (36–42):** 36 Which campaigns paid back (ROI>1)? 37 Incremental volume attributable to a
campaign? 38 Best-performing offer type? 39 Campaign effect by region/fuel? 40 Loyalty enrolment lift
from campaigns? 41 Digital-adoption lift? 42 Spend reallocation to highest-ROI regions?

**Capacity (43–47):** 43 Which stations are volume-saturated (need more pumps/tanks 🔵)? 44 Demand vs
throughput headroom by station? 45 Peak-day/seasonal capacity stress? 46 Where would a new outlet add
net volume (🟡)? 47 Tank dry-out frequency vs replenishment cadence (🔵)?

**Customer (48–53):** 48 Footfall trend by station/region? 49 ARPC by loyalty vs non-loyalty? 50 CSAT by
region and its drivers? 51 Digital-payment adoption by cohort? 52 Loyalty penetration and redemption?
53 Which customer segments are we losing (🟡)?

---

## 11. Executive Decisions (common)

Reallocate marketing spend to highest-ROI regions/campaigns 🟢 · Fix/repair top-downtime stations 🟢 ·
Expand loyalty program / offers 🟢 · Rationalise or turn-around bottom-decile outlets 🔵 · Add pumps/
tanks (capacity) at saturated stations 🔵 · Shift fuel mix / push premium-fuel promotion 🔵 · Investigate
anomaly-flagged stations (leakage/compliance) 🟢 · Drive digital-payment adoption 🟢 · Adjust staffing to
productivity 🔵 · Site new outlets in under-penetrated cities 🟡 · Set region-level volume/margin targets 🔵.

---

## 12. Dashboard Blueprint (executive)

- **Hero KPIs (row):** Revenue ₹ · Sales Volume (L) · Blended Margin % · Realisation ₹/L · Station Uptime %.
- **Charts:** Revenue+Volume dual-axis trend (with forecast) · Fuel-mix stacked area · Region/City
  contribution bar · Campaign ROI bar · Downtime & CSAT watch (small multiples) · Loyalty & digital
  adoption trend.
- **Tables:** Station leaderboard (top/bottom by margin & volume) · Anomaly-flag list · Campaign ROI table.
- **Filters:** Date range · Region▸State▸City · Fuel Type · Station · Campaign · Anomaly flag.
- **Maps:** station-level India map coloured by revenue/margin, sized by volume (🟣 — needs lat/long, not
  in data → geocode from station master).
- **Drill-downs:** Region ▸ City ▸ Station ▸ Fuel ▸ Day; Campaign ▸ Region; Downtime ▸ Station ▸ cause.
- *Note (🟢 from Phase 51A): the platform builds this class of dashboard well when a clean time spine +
  revenue concept are present — both hold here.*

---

## 13. Executive Memo Blueprint (weekly)

Priority-ordered sections: **1** Executive Summary (revenue posture + the one driver — volume vs price).
**2** Regional performance (winners/laggards). **3** Fuel-mix & realisation. **4** Marketing
effectiveness (campaign ROI). **5** Service & reliability risk (downtime, CSAT, anomalies). **6** Loyalty
& digital adoption. **7** Forecast & outlook. **8** Decision required + expected outcome. **9** Supporting
evidence (figures traced to the fact). *(Mirrors the platform's existing memo section set — 🟢 verified in
Phase 51A memo output — so no new memo engine is needed; only the retail vocabulary changes.)*

---

## 14. Executive Presentation Blueprint (board)

Opening → network revenue & volume headline · Situation → growth is volume-led vs price-led · Complication
→ margin compression / downtime hotspots / anomaly clusters · Evidence → region + campaign + fuel-mix
charts · Decision → reallocate marketing, fix downtime stations, expand loyalty · Roadmap → 30/60/90-day
actions & owners · Forecast → demand projection with confidence. *(Maps 1:1 onto the existing StoryPlan
arc opening▸situation▸complication▸evidence▸decision▸action▸appendix — 🟢 verified live.)*

---

## 15. SQL Pattern Library (illustrative — over `fact_retail_sales`)

- **Top/Bottom stations:** `SELECT station_id, SUM(revenue_inr) r FROM f GROUP BY 1 ORDER BY r DESC/ASC LIMIT 10`
- **Revenue growth (YoY):** compare `SUM(revenue_inr)` by fiscal period vs prior — *(🔵 guard partial
  periods — see Phase 51A §3.4)*.
- **Realisation ₹/L:** `SUM(revenue_inr)/NULLIF(SUM(sales_liters),0)` by region/fuel.
- **Fuel mix:** `SUM(sales_liters) … GROUP BY fuel_type` ÷ window total.
- **Uptime / downtime:** `1 - SUM(downtime_minutes)/(1440*COUNT(DISTINCT date_id))` per station.
- **Marketing ROI:** Δ`SUM(revenue_inr)` (campaign vs baseline window) ÷ `SUM(marketing_spend)`.
- **Loyalty penetration:** `MAX(loyalty_members)/SUM(customers)` per station (semi-additive care).
- **Anomaly hotspots:** `AVG(anomaly_flag) … HAVING AVG(anomaly_flag) > threshold`.

---

## 16. Visualization Library (KPI → ideal viz)

Revenue/Volume trend → **dual-axis line + forecast band** · Realisation → **line vs price benchmark** ·
Fuel mix → **stacked area / 100% bar** · Region contribution → **ranked bar / choropleth map** · Station
leaderboard → **top/bottom bar or table** · Margin % → **KPI tile + distribution box** · Uptime/Downtime →
**bullet vs 98% target** · CSAT → **gauge / trend** · Campaign ROI → **bar (ROI, colour +/−)** · Loyalty &
Digital adoption → **line %** · Anomaly rate → **heatmap (Station×Day)** · Marketing spend vs revenue →
**scatter w/ ROI iso-lines**.

---

## 17. Enterprise Knowledge Pack Specification (`organizations/hpcl/retail`)

**Design rule:** `inherits: ["core/time","core/geography","core/finance","core/products","core/people"]`
and rely on **org→generic fallback** for the common retail concepts. **Only the ADD rows below are new.**
Every `concept_role` is a member of the live `ConceptRole` enum (🟢 the Compatibility-Bridge guardian:
`revenue, cost, profit, margin, price, quantity, discount, rating, inventory, tenure, retention,
utilization, throughput, category, location, status, outcome, other`).

**Concepts — REUSE (do NOT redefine):** `revenue, cost, gross_profit, gross_margin` (core/finance) ·
`region/state/city` (core/geography) · `period` (core/time) · `outlet, footfall, units_sold, discount,
inventory_on_hand, sell_through` (generic/retail). *For HPCL, extend `outlet` aliases with
`station, station_id, HP###, RO` and map `footfall`←`Customers`.*

**Concepts — ADD (fuel-specific):**

| id | name | aliases | role (valid) | agg | unit | polarity | note |
|---|---|---|---|---|---|---|---|
| `sales_volume_liters` | Sales Volume | `sales_liters, litres, liters, volume, kl` | `quantity` | sum | litres | higher | the operational scale metric |
| `realisation_per_litre` | Realisation | `realisation, rupees_per_litre, price_per_litre, ₹/l` | `price` | avg(ratio) | ₹/L | context | revenue÷volume |
| `fuel_type` | Fuel Type | `fuel, product_grade, petrol, diesel, premium, cng` | `category` | none | — | neutral | margin-mix driver |
| `loyalty_member` | Loyalty Members | `loyalty, members, loyalty_members, enrolled` | `retention` | snapshot | count | higher | repeat-customer signal |
| `campaign` | Campaign | `campaign, offer, promo, scheme` | `category` | none | — | neutral | demand generator |
| `marketing_spend` | Marketing Spend | `marketing_spend, promo_spend, ad_spend` | `cost` | sum | ₹ | lower(eff.) | ROI numerator base |
| `station_downtime` | Downtime | `downtime, downtime_minutes, outage` | `tenure` | sum | minutes | lower | ⚠ imperfect role fit (🟡) |
| `digital_payment_share` | Digital Payments % | `digital_payments_percent, cashless_pct, upi_share` | `utilization` | avg | percent | higher | ⚠ adoption-rate proxy (🟡) |
| `customer_satisfaction` | CSAT | `customer_satisfaction, csat, satisfaction_score` | `rating` | avg | score | higher | 1–5 |
| `station_uptime` | Uptime % | `uptime, availability` | `utilization` | avg(ratio) | percent | higher | derived 1−downtime |
| `anomaly_flag` | Anomaly | `anomaly, anomaly_flag, exception` | `outcome` | avg→rate | 0/1 | lower | reconciliation/leakage |

> ⚠️ **Honesty note (🟡):** `downtime→tenure`, `digital_payment→utilization`, `anomaly→outcome` are the
> **closest** valid roles, not perfect semantic matches. The `ConceptRole` enum has no `reliability`,
> `adoption`, or `risk` role. **Recommendation (🟣):** either accept these bridges, or (a larger,
> separately-approved change) extend the enum — do **not** invent roles in the pack, as the bridge
> validator will reject them.

**KPIs (kpis.json):** REUSE `net_revenue, gross_margin_pct` (generic). ADD `sales_volume` (higher,
number), `realisation_per_litre` (context, currency/ratio), `station_uptime` (higher, percent),
`marketing_roi` (higher, ratio), `loyalty_penetration` (higher, percent), `fuel_mix` (context, percent),
`anomaly_rate` (lower, percent) — each with `direction`, `format`, `related_dimensions`.

**Dimensions (dimensions.json):** REUSE region/product/period. ADD `station` (hierarchy region▸state▸
city▸station), `fuel_type`, `campaign`.

**Relationships (relationships.json):** REUSE footfall→units→revenue, discount→revenue, revenue→
gross_profit. ADD sales_volume→revenue (drives), realisation→revenue (scales), marketing_spend→footfall
(drives), fuel_type→gross_margin (shifts), downtime→station_uptime (reduces), station_uptime→sales_volume
(drives), loyalty_member→footfall (drives), temperature→sales_volume (drives, exogenous).

**Narratives (narratives.json):** subject_singular "the fuel-retail network", subject_plural "outlets and
regions", metric_noun "sales", actor_terms ["stations","regions","fuel grades","campaigns"]; narrative
motifs: "volume-led vs price-led", "margin compression", "downtime lost-sales", "loyalty ARPC lift".

**Business rules (business_rules.json):** REUSE non_negative_margin, non_negative_units. ADD
`0 ≤ digital_payment_share ≤ 100` (error), `0 ≤ profit_margin ≤ 100` (warning), `downtime_minutes ≤ 1440`
per day (warning), `realisation within [price_floor, price_ceiling]` (🔵 warning — bounds from fuel-price
benchmark), `loyalty_members ≤ customers_cumulative` (warning).

**Glossary (glossary.json):** REUSE SKU/Footfall/Markdown. ADD Realisation, Fuel Mix, Dry-out, Forecourt,
Dip Reconciliation, COCO/DODO/CODO, CSAT, RO (Retail Outlet).

**Validation rules (🟢 pack-gate):** every concept_role ∈ ConceptRole; unique aliases across inheritance;
KPI `direction` present; no broken concept refs; `_meta.status="approved"` before runtime load.

---

## 18. Future HPCL Mapping (where real systems plug in)

*All rows 🟡 Assumption / 🔵 Industry-Standard unless marked. **No HPCL-specific table/field names are
asserted.***

| Model element | Likely real source | Mapping note | Tag |
|---|---|---|---|
| `fact_retail_sales` grain | Forecourt automation + SAP SD/FICO daily reconciliation | one row/Station/Fuel/Day → the dataset already matches this grain | 🟢 grain / 🔵 source |
| `dim_station` (SCD2) | SAP MM/SD business-partner & site master | `Station_ID`↔site code; dealer/format/commission attrs | 🔵 |
| `Revenue_INR`, margin | SAP SD billing / FICO | map to `revenue`, `gross_margin` (core/finance) | 🔵 |
| `Sales_Liters` | ATG / dispenser meter reads | map to `sales_volume_liters` | 🔵 |
| `Downtime_Minutes` | SAP PM / IBM Maximo notifications | map to `station_downtime` | 🔵 |
| `Loyalty_Members`, CSAT | Loyalty/CRM platform | map to `loyalty_member`, `customer_satisfaction` | 🔵 |
| `Digital_Payments_Percent` | payment gateway / wallet app | map to `digital_payment_share` | 🟡 |
| `Campaign`, `Marketing_Spend` | Campaign-management tool | map to `campaign`, `marketing_spend` | 🔵 |
| Existing **Power BI / Excel** retail reports | BI layer | their measure definitions should be diffed against §6 KPI Library before pack sign-off | 🟣 |
| **Data dictionaries** | HPCL retail MDM | authoritative source for aliases/synonyms → feed `synonyms.json` | 🟣 |

**Onboarding path (🟣):** run the existing **Knowledge Acquisition Engine (Phase 50)** on a real HPCL
retail schema/DDL → produces a *draft* `organizations/hpcl/retail` pack → business review against this
spec → validate → approve → publish. This spec is the review rubric.

---

### Cross-references
Builds on **Phase 51A HPCL Domain Audit** (dataset evidence) and **Phase 51A Enterprise Domain Audit**
(platform limits — esp. §3.4 partial-period YoY, §3.1 EKL-bridge dormancy). Companion:
**Phase 51B HPCL Terminal Logistics Domain Spec**. No code or platform behaviour was changed.
