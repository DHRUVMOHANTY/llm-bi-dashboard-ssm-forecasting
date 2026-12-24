# Phase 51A — HPCL Domain Audit (Dataset-Based)

**Mission:** treat the datasets already in `Downloads/` as *proxy enterprise datasets* for HPCL
business domains, and specify **what each HPCL domain's Enterprise Knowledge should contain**. This is
a knowledge-authoring audit, not a platform audit. No code written, no platform audited.
**Scope:** Retail, Supply Chain, Logistics, Manufacturing, Finance, Procurement, Inventory, Asset
Management, HR, Healthcare, Insurance. **Excluded by instruction:** Energy, Oil & Gas, Aviation.
**Date:** 2026-07-01 · **Perspective:** written as if for the HPCL CEO — blunt about what is real,
what is a stretch, and what does not exist.

---

## A. Dataset inventory (what is actually in Downloads)

All 22 files were opened and inspected (columns + samples + row counts). Classified by business value:

| Dataset | Rows | What it really is | HPCL domain fit | Quality |
|---|--:|---|---|---|
| **hpcl_retail_sales_huge.csv** | 29,200 | HPCL fuel-station daily sales (region/city/fuel/station, liters, revenue ₹, customers, margin, marketing, loyalty, downtime, satisfaction, campaign, anomaly flag) | **Retail (native)** | ★★★★★ |
| hpcl_retail_sales.csv | 28 | Same schema, tiny sample | Retail (native) | ★★☆ (toy size) |
| **gate_traffic.csv** | 94,719 | Truck gate-in/out movements (truck no, cargo, gate, dwell mins, load tons, driver wait) | **Logistics (native-shaped)** | ★★★☆ (dates corrupt: `+200000-12-31`) |
| **Future_Truck_Forecast_With_Predictions.csv** | 4,000 | Terminal gate throughput + forecast (commodity, operation Export/Import, customer, declared tons, gate capacity, utilization, congestion) | **Logistics / Supply Chain (native-shaped)** | ★★★★ |
| **northwind.db** | ~3k | Wholesale distribution (Orders, Order Details, Products, Suppliers, Categories, Shippers, Inventory levels) | **Supply Chain / Procurement / Inventory** | ★★★★★ (relational) |
| **train_clean_data.csv** (×2 dup) | 517 | Loan approval (applicant income, loan amount/term, credit history, status) | **Finance (credit/lending)** | ★★★☆ (pre-dummified) |
| **Synthetic_Disease_Prediction_Data.csv** | 3,757 | Blood-panel diagnostics (WBC/RBC/HGB/PLT + Anemia/Lymphocytosis flags) | **Healthcare** | ★★★ (3 junk `Unnamed` cols) |
| **cardekho_imputated.csv** (×2 dup) | 15,411 | Used-vehicle resale (brand/model, vehicle age, km driven, engine, selling price) | **Asset Management (fleet valuation proxy)** | ★★★★ |
| WA_Telco_Customer_Churn.csv | 7,043 | Telecom subscription churn (tenure, contract, monthly/total charges, churn) | Retail-CRM / retention proxy | ★★★★ |
| CO2 Emissions_Canada.csv | 7,385 | Vehicle spec → emissions (engine size, cylinders, fuel consumption) | Manufacturing (product-spec proxy, weak) | ★★★ |
| Travel.csv (×3 dup) | 4,888 | Travel-package purchase propensity (pitch, product, income) | Marketing/Sales (tangential) | ★★★ |
| Chinook_Sqlite.sqlite | ~15k | Digital media store (already a platform benchmark) | Retail (media, secondary) | ★★★★ |
| Social_Network_Ads.csv / KNN Dataset.csv | 400 | Identical toy (Age, Salary, Purchased) | Marketing propensity (toy) | ★☆ |
| clean_weather / modified_weather_powerbi.csv | 365 / 1,462 | Daily weather | **Not a domain** — demand-driver *feature* | n/a |
| height-weight.csv | 23 | Toy | None | ☆ |

**Honest CEO note:** of 22 files, ~10 carry real business signal; the rest are ML-teaching toys,
duplicates, or exogenous weather feeds. Three files are *genuinely HPCL-shaped* and were clearly
prepared for this platform: **hpcl_retail_sales**, **gate_traffic**, **Future_Truck_Forecast**. Those
three plus **northwind** are the backbone of this audit.

---

## B. Per-domain knowledge specification

Each domain below answers the 12 required questions for its representative dataset(s).

---

### 1. RETAIL — *Fuel-Station Retail* · ★ flagship
**Representative dataset:** `hpcl_retail_sales_huge.csv` (29,200 rows) — HPCL's own retail fuel data.

1. **Domain:** downstream fuel retail — station-level daily sales, marketing, loyalty, service quality.
2. **Entities:** Station, Region, City, Fuel Product, Campaign, Loyalty Member, Customer (aggregate),
   Employee (count), Day.
3. **KPIs (present):** Revenue ₹, Sales Liters, Customers, Profit Margin %, Marketing Spend, Customer
   Satisfaction, Downtime Minutes, Digital Payments %, Loyalty Members. **Derivable:** Revenue per
   Liter (realisation), Revenue per Customer (ARPC), Sales per Station, Margin ₹ (Revenue×Margin%),
   Marketing ROI (ΔRevenue/Spend), Loyalty penetration (Members/Customers), Uptime %, Fuel mix
   (Petrol vs Diesel share), Sales per Employee.
4. **Dimensions:** Region, City, Fuel_Type, Station_ID, Campaign, Date (day/month), Anomaly_Flag,
   Temperature band.
5. **Measures:** Sales_Liters (additive), Revenue_INR (additive), Customers (additive/count),
   Profit_Margin (avg %), Marketing_Spend (additive), Customer_Satisfaction (avg), Downtime_Minutes
   (additive), Digital_Payments_Percent (avg), Loyalty_Members (semi-additive).
6. **Relationships:** Station → Region → City (geo hierarchy); Station → Fuel_Type (mix); Day → Campaign
   (promo calendar); Temperature/Weather → Sales (demand driver; join to weather feed).
7. **Executive questions:** Which regions/stations drive revenue and margin? Is volume growth real or
   price-led (₹/L)? Which campaigns paid back? Where is downtime destroying sales? Is digital-payment
   and loyalty adoption rising? Petrol vs Diesel mix shift? Which stations are anomalous?
8. **Executive narratives:** "Revenue up X% but ₹/L flat → growth is volume, not price." "West region
   carries N% of margin; Diesel margin compressing." "Downtime at k stations cost ~₹M in lost sales."
   "Loyalty members convert at higher ARPC — expand the program."
9. **Dashboard:** KPI row (Revenue, Sales Liters, Margin %, Customers) → Region/City map → Fuel-mix
   trend → Campaign ROI → Station leaderboard (top/bottom by margin) → Downtime & Satisfaction watch →
   Revenue forecast.
10. **Memo:** Executive Summary (revenue posture + driver), Regional performance, Fuel-mix & realisation,
    Marketing effectiveness, Service quality (downtime/CSAT) risk, Loyalty & digital adoption,
    Recommendation + Expected outcome.
11. **Presentation storyline:** Opening (network revenue) → Situation (growth is volume vs price) →
    Complication (margin compression / downtime hotspots) → Evidence (region + campaign) → Decision
    (reallocate marketing, fix downtime stations) → Action (90-day) → Forecast.
12. **EKL to encode:** concepts Sales Volume(throughput), Revenue(revenue), Realisation ₹/L(ratio),
    Profit Margin(margin), Footfall/Customers(quantity), Marketing Spend(cost), Loyalty Member(count),
    Downtime(reliability), Digital Payment %(adoption); synonyms liters↔volume, INR↔revenue, HP###↔
    station; KPI defs w/ direction (margin↑ good, downtime↓ good); narratives "volume-led vs price-led",
    "margin compression". **Pack status: EXISTS (`generic/retail`)** — but needs a *fuel-retail* BU pack
    (liters, realisation ₹/L, fuel-mix, station uptime) inheriting core retail.

---

### 2. LOGISTICS — *Terminal / Gate Operations* · ★ native-shaped, high HPCL value
**Representative datasets:** `gate_traffic.csv` (94,719 movements) + `Future_Truck_Forecast_With_Predictions.csv` (4,000).

1. **Domain:** inbound/outbound truck logistics at a terminal/depot — gate throughput, dwell,
   congestion, capacity planning.
2. **Entities:** Truck, Cargo/Consignment, Gate, Commodity, Customer (Tata Steel/FCI), Operation
   (Load/Unload, Export/Import), Storage Type, Hour/Day.
3. **KPIs (present):** Truck Count, Gate Utilization, Congestion Index, Dwell Time (mins), Driver
   Waiting Time, Load Weight (tons), Declared Qty (tons), Gate Capacity (trucks/hr), Traffic Level.
   **Derivable:** Throughput tons/day, Avg dwell per gate, Turnaround time (exit−entry), Gate
   utilization vs capacity, Peak-hour share, Wait-time SLA breaches, Tons per truck (load efficiency),
   Congestion by commodity.
4. **Dimensions:** Gate, Commodity, Operation type, Customer, Cargo/Storage type, Date, Hour,
   Peak_Hour_Flag, Traffic_Level.
5. **Measures:** dwell_time_minutes (avg), driver_waiting_time (avg), load_weight_tons (additive),
   Declared_Qty_Tons (additive), Predicted_Truck_Count (additive), Gate_Utilization (avg %),
   Congestion_Index (avg).
6. **Relationships:** Truck movement → Cargo → Commodity; Movement → Gate → Gate capacity; Movement →
   Customer; Hour → Peak flag → Congestion (throughput → congestion causal chain).
7. **Executive questions:** Where are the throughput bottlenecks (gate × hour)? What is avg turnaround
   and where does it breach SLA? Which commodities/customers cause congestion? Is capacity utilised or
   wasted? What driver-wait cost are we absorbing? Forecasted truck load next period?
8. **Executive narratives:** "Gate-B at peak hours runs >100% capacity → congestion; shift Iron-Ore
   slots off-peak." "Avg dwell N mins; k% breach the 2-hr SLA, concentrated in Break-Bulk." "Predicted
   truck count rises M% → pre-stage lanes."
9. **Dashboard:** KPI row (Truck Count, Avg Dwell, Gate Utilization, Congestion) → Gate×Hour heatmap →
   Commodity/customer mix → Dwell & wait distribution → SLA-breach watch → Truck-count forecast.
10. **Memo:** Throughput summary, Bottleneck analysis (gate/hour), SLA & driver-wait risk, Commodity/
    customer concentration, Capacity plan recommendation, Expected outcome.
11. **Presentation storyline:** Opening (daily throughput) → Situation (utilization vs capacity) →
    Complication (peak-hour congestion / SLA breach) → Evidence (gate×hour, commodity) → Decision
    (slot management, lane addition) → Action → Forecast.
12. **EKL to encode:** concepts Throughput(throughput), Dwell Time(cycle-time, ↓good), Turnaround
    (cycle-time), Gate Utilization(utilization), Congestion Index(risk), Driver Wait(service, ↓good),
    Load Weight(volume), Capacity(capacity); synonyms dwell↔turnaround, tons↔volume, gate↔terminal;
    KPI directions (utilization↑ to a cap, dwell/wait/congestion↓); narratives "bottleneck",
    "capacity vs demand", "SLA breach". **Pack status: EXISTS (`generic/logistics`)** — needs a
    *terminal-ops* BU pack (gate, dwell, congestion, capacity) — currently ontology-thin.
    **Data-quality flag for CEO:** `gate_traffic` entry dates are corrupted (year 200000) → the platform
    cannot build a time spine on it; use `Future_Truck_Forecast` (clean dates) for any trend/forecast.

---

### 3. SUPPLY CHAIN — *Wholesale Distribution* · proxy: northwind
**Representative dataset:** `northwind.db` (Orders, Order Details, Products, Suppliers, Shippers).

1. **Domain:** order-to-delivery wholesale distribution across suppliers, products, customers, carriers.
2. **Entities:** Order, Order Line, Product, Supplier, Category, Customer, Shipper, Employee.
3. **KPIs:** Revenue, Order Count, Units Sold, Freight cost, On-time/lead time (Order→Shipped→Required),
   Fill rate, Supplier contribution, Carrier cost share. **Derivable:** avg order value, days-to-ship,
   backorder rate, revenue per supplier/category.
4. **Dimensions:** Category, Product, Supplier, Customer country/region, Shipper, Order date.
5. **Measures:** Revenue (line price×qty), Quantity, Freight, Units In Stock/On Order, Reorder Level.
6. **Relationships:** Supplier → Product → Order Line → Order → Customer; Order → Shipper (declared FKs,
   clean star — the platform's strongest relational proxy).
7. **Executive questions:** Which suppliers/categories drive revenue? Lead-time & freight efficiency by
   carrier? Where is stock-out / over-order risk? Demand concentration by customer/region?
8. **Narratives:** "Top-3 suppliers = N% of revenue → concentration risk." "Carrier X freight/unit
   highest with worst lead time." "Reorder gaps in category Y."
9. **Dashboard:** Revenue KPIs → supplier/category contribution → carrier lead-time & freight → inventory
   posture → demand-by-region → revenue forecast.
10. **Memo:** distribution performance, supplier concentration risk, carrier efficiency, inventory risk,
    recommendation.
11. **Storyline:** revenue → supplier concentration → carrier/lead-time complication → evidence →
    diversification decision → action → forecast.
12. **EKL to encode:** Supplier(entity), Lead Time(cycle-time), Fill Rate(service), Freight(cost),
    Order(transaction), Fulfilment(throughput). **Pack status: NONE dedicated** — logistics pack is
    adjacent; supply-chain needs its own concepts (supplier, lead time, fill rate). **GAP.**

---

### 4. INVENTORY — proxy: northwind + hpcl_retail
**Representative:** `northwind.db` (`UnitsInStock`, `UnitsOnOrder`, `ReorderLevel`).
- **Entities:** Product, Warehouse (implicit), Supplier. **KPIs:** stock on hand, units on order,
  reorder breaches, stock cover (days), stockout risk, dead-stock, inventory turns. **Dimensions:**
  Product, Category, Supplier. **Measures:** UnitsInStock, UnitsOnOrder, ReorderLevel (all semi-additive
  snapshots). **Questions:** what is below reorder? stock cover by category? slow-movers? **Narrative:**
  "k SKUs below reorder → expedite; category Z overstocked." **Dashboard:** stock posture, reorder-breach
  list, cover-days, turns. **EKL:** Stock on Hand(inventory), Reorder Point(threshold), Stock Cover
  (ratio), Turns(efficiency), semi-additive rule (snapshot, no SUM over time). **Pack status: partial**
  (inventory concepts live inside retail/manufacturing packs); **no dedicated inventory pack. GAP.**

---

### 5. PROCUREMENT — proxy only: northwind supplier side · **weak**
- No dedicated procurement dataset exists in Downloads. Northwind's Supplier→Product→purchasing side is
  the only proxy. **Entities:** Supplier, Purchase Order (implicit via inbound), Product. **KPIs
  (derivable, not present):** purchase spend, supplier count, PO cycle time, price variance, on-time
  supply, spend concentration. **Dimensions:** Supplier, Category, Country. **Narrative:** "spend
  concentrated in few suppliers → negotiation leverage / single-source risk." **EKL:** Purchase Spend
  (cost), Supplier(entity), PO Cycle Time(cycle-time), Price Variance(variance), Spend Concentration
  (risk). **Pack status: NONE. GAP (data + pack).** *Recommend a real PO dataset* (purchase orders w/
  supplier, item, qty, unit price, order/receipt dates).

---

### 6. FINANCE — *Credit / Lending* · proxy: loan approvals
**Representative dataset:** `train_clean_data.csv` (517 loan applications).

1. **Domain:** retail credit / loan underwriting (also a proxy for HPCL customer-credit & receivables).
2. **Entities:** Loan Application, Applicant, Co-applicant, Property area.
3. **KPIs:** Approval rate, Loan Amount (avg/total), Loan-to-Income ratio, Credit-history pass rate,
   Term, Default/rejection rate. **Derivable:** exposure by segment, DTI, approval by credit history.
4. **Dimensions:** Gender, Marital status, Education, Self-employed, Property area, Dependents.
5. **Measures:** ApplicantIncome, CoapplicantIncome, LoanAmount, Loan_Amount_Term, Credit_History (0/1),
   Loan_status_Y (outcome rate).
6. **Relationships:** Applicant → Loan; Credit_History → Approval (driver).
7. **Questions:** what drives approval? exposure concentration? income-vs-loan risk? segment default?
8. **Narratives:** "Credit history is the dominant approval driver (k× odds)." "Urban semi-urban
   approval gap." "High DTI cohort = elevated risk."
9. **Dashboard:** approval-rate KPIs → segment approval → DTI distribution → exposure by area → risk
   cohorts.
10. **Memo:** portfolio summary, approval drivers, exposure/DTI risk, policy recommendation.
11. **Storyline:** portfolio → approval drivers → high-risk cohort complication → evidence → policy
    decision → action.
12. **EKL to encode:** Loan Amount(exposure/currency), Approval Rate(rate), DTI(ratio), Credit History
    (score), Default(risk, outcome). **Pack status: EXISTS (`generic/finance`)** — extend with
    credit/lending concepts (exposure, DTI, approval rate, default) as a BU pack.

---

### 7. MANUFACTURING — **weak proxy**, real gap
- Best available: `CO2 Emissions_Canada.csv` (vehicle product specs → emissions) — a *product
  engineering* table, not a production/OEE table. **Entities:** Product/Model, Make, Vehicle Class.
  **KPIs (derivable):** avg fuel consumption, emissions per class, spec distribution — **but no yield,
  OEE, downtime, defect, throughput** (the real manufacturing KPIs). **EKL to encode (target):** OEE
  (utilization), Yield(quality-rate), Throughput, Scrap/Defect(quality), Downtime(reliability). **Pack
  status: EXISTS (`generic/manufacturing`, ontology-heavy) but NO representative dataset.** **GAP (data).**
  *Recommend a production dataset* (line, shift, units produced/planned, defects, downtime) so the
  manufacturing pack can be validated.

---

### 8. ASSET MANAGEMENT — *Fleet Valuation* · proxy: cardekho
**Representative dataset:** `cardekho_imputated.csv` (15,411 vehicles).
- Maps to HPCL **fleet/asset depreciation & disposal** (age, usage → residual value). **Entities:**
  Vehicle/Asset, Brand, Model, Seller type, Fuel type. **KPIs:** Resale value (avg), Depreciation vs
  age, Value per km, Utilisation (km driven), Residual-value curve, Disposal price realisation.
  **Dimensions:** Brand, Model, Fuel type, Transmission, Seller type, Age band. **Measures:**
  selling_price (currency), vehicle_age, km_driven, engine, max_power, mileage. **Relationships:**
  Brand → Model → Vehicle; Age/km → Price (depreciation driver). **Questions:** how fast do assets
  depreciate by class? optimal disposal age? value retention by brand? **Narrative:** "Assets lose k%
  value per year; dispose before the age-N cliff; Diesel retains value better." **EKL to encode:**
  Asset Value(currency), Depreciation(rate, ↓), Utilisation(km, throughput), Residual Value(ratio),
  Age(dimension). **Pack status: `core/assets` module exists; NO BU pack.** **GAP (pack).**

---

### 9. HR — **no dataset**, real gap
- No HR dataset in Downloads (height-weight is a toy). Partial signals only: `hpcl_retail_sales_huge`
  has `Employee_Count`; the platform's `adventureworks` carries employee demographics.
- **Target EKL (target KPIs):** Headcount, Attrition rate, Tenure, Cost-to-hire, Revenue per Employee,
  Absenteeism, Engagement. **Pack status: `core/people` module exists; NO HR BU pack. GAP (data + pack).**
  *Recommend the IBM HR Analytics Attrition dataset* (age, department, job role, monthly income,
  attrition, tenure, satisfaction) — the standard, clean HR proxy.

---

### 10. HEALTHCARE — representative: disease diagnostics
**Representative dataset:** `Synthetic_Disease_Prediction_Data.csv` (3,757 blood panels).
- **Entities:** Patient/Sample, Test panel, Reference group, Condition (Anemia/Lymphocytosis).
  **KPIs:** abnormal-result rate, condition prevalence, panel averages (HGB, WBC, PLT), % flagged, by
  age/gender cohort. **Dimensions:** Gender, Ref. group (Adult male/female), Age band, Condition flags.
  **Measures:** WBC, RBC, HGB, HCT, PLT (all averageable clinical values). **Questions:** condition
  prevalence by cohort? which panels drive abnormal flags? age/gender risk skew? **Narrative:** "Anemia
  prevalence k% concentrated in cohort X → screening focus." **EKL to encode:** Prevalence(rate),
  Abnormal Flag(outcome), clinical panels as averageable measures (never SUM), Cohort(dimension). **Pack
  status: NONE. GAP (pack).** **Data note:** drop the 3 trailing `Unnamed:` junk columns.
  *(For HPCL this proxies occupational-health / medical-benefits analytics.)*

---

### 11. INSURANCE — **no clean dataset**, real gap
- No genuine insurance dataset in Downloads. `Travel.csv` is *travel-package sales propensity*
  (ProdTaken), not insurance; `Telco` is subscription. **Target EKL (target):** Premium(revenue), Claims
  (cost), Loss Ratio(claims/premium), Claim Frequency, Severity, Combined Ratio, Retention. **Pack
  status: NONE. GAP (data + pack).** *Recommend the classic `insurance.csv`* (age, sex, bmi, smoker,
  region, charges) — which the platform already added a Phase-44 *insurance domain signature* for, so a
  dataset + pack would immediately light up.

---

### Excluded / weak (honest disclosure)
- **Weather** (`clean_weather`, `modified_weather_powerbi`): not a domain — a **demand-driver feature**
  to *join into* Retail/Logistics, not to model alone.
- **Social_Network_Ads / KNN Dataset** (identical 400-row toy), **height-weight** (23 rows): ML-teaching
  toys, no enterprise signal — excluded.
- **Travel.csv (×3), CO2 Emissions**: tangential to HPCL's requested domains; used only as weak proxies.
- **Duplicates:** `Travel (1/2).csv`, `cardekho (1).csv`, `train clean data.csv` — same data, dedupe.

---

## C. HPCL Domain Matrix

| Domain | Representative dataset | Core concepts (to encode) | Signature KPIs | Executive narratives | EKL pack status |
|---|---|---|---|---|---|
| **Retail (fuel)** | hpcl_retail_sales_huge.csv (native, 29k) | Volume, Revenue, Realisation ₹/L, Margin, Footfall, Loyalty, Downtime, Digital% | Revenue, Sales Liters, Margin %, ₹/L, Marketing ROI, Uptime | volume-led vs price-led; margin compression; loyalty ARPC | **EXISTS** (retail) — needs fuel-retail BU pack |
| **Logistics (terminal)** | gate_traffic + Future_Truck_Forecast (native) | Throughput, Dwell, Turnaround, Gate Utilization, Congestion, Capacity, Driver-wait | Truck Count, Avg Dwell, Utilization, SLA breach, tons/day | bottleneck at peak; SLA breach; capacity vs demand | **EXISTS** (logistics) — needs terminal-ops BU pack |
| **Supply Chain** | northwind.db | Supplier, Lead Time, Fill Rate, Freight, Fulfilment | Revenue, Lead time, Fill rate, Freight/unit, supplier concentration | supplier concentration risk; carrier efficiency | **GAP** (adjacent to logistics) |
| **Inventory** | northwind.db | Stock on Hand, Reorder Point, Cover Days, Turns (semi-additive) | Stock cover, reorder breaches, turns, dead-stock | below-reorder SKUs; overstock | **PARTIAL** (inside retail/mfg) |
| **Finance (credit)** | train_clean_data.csv | Exposure, Approval Rate, DTI, Credit Score, Default | Approval rate, avg loan, DTI, default rate | credit history drives approval; DTI risk cohort | **EXISTS** (finance) — extend to lending |
| **Procurement** | northwind (supplier side, weak) | Purchase Spend, Supplier, PO Cycle Time, Price Variance | spend, supplier count, PO cycle, price variance | spend concentration; single-source risk | **GAP** (data + pack) |
| **Asset Management** | cardekho_imputated.csv | Asset Value, Depreciation, Utilisation, Residual Value | resale value, depreciation/yr, value/km, disposal age | depreciation cliff; disposal timing | **GAP** (core/assets only) |
| **Manufacturing** | CO2 Emissions (weak proxy) | OEE, Yield, Throughput, Defect, Downtime | OEE, yield %, scrap %, downtime | (needs real production data) | **EXISTS** (mfg) but **no dataset** |
| **HR** | *none* (adventureworks proxy) | Headcount, Attrition, Tenure, Rev/Employee | attrition rate, tenure, cost-to-hire | attrition hotspots; engagement | **GAP** (core/people only) |
| **Healthcare** | Synthetic_Disease_Prediction.csv | Prevalence, Abnormal Flag, clinical panels (avg) | abnormal-rate, prevalence, cohort skew | condition prevalence by cohort | **GAP** (pack) |
| **Insurance** | *none* (recommend insurance.csv) | Premium, Claims, Loss Ratio, Frequency, Severity | loss ratio, claim freq/severity, retention | loss-ratio deterioration | **GAP** (data + pack) |

---

## D. Domain rankings

**1) Importance to HPCL** (business centrality)
1. Retail (fuel) — core revenue engine · 2. Logistics/Terminal — core physical operations ·
3. Supply Chain · 4. Inventory · 5. Procurement · 6. Finance · 7. Asset Mgmt (fleet) · 8. HR ·
9. Manufacturing (HPCL is process, not discrete — lower) · 10. Healthcare (occupational, support) ·
11. Insurance (support).

**2) Dataset quality / fitness** (what we actually have)
1. Retail (native, 29k, rich) · 2. Supply Chain (northwind, relational) · 3. Logistics
(Future_Truck clean; gate_traffic large but **dates corrupt**) · 4. Asset Mgmt (cardekho, 15k) ·
5. Healthcare (3.7k, minor junk cols) · 6. Finance (517 rows, small + pre-dummified) ·
7. Inventory (northwind snapshot only) · 8. Manufacturing (proxy only) · 9. Procurement (proxy only) ·
10. HR (none) · 11. Insurance (none).

**3) EKL readiness** (how close to a working pack)
- **Ready-ish (pack exists, needs BU specialisation):** Retail, Logistics, Finance, Manufacturing(pack
  but no data).
- **Half (concepts in a core module / adjacent pack):** Inventory, Asset Mgmt, HR, Supply Chain.
- **Cold (no pack, no concepts):** Procurement, Healthcare, Insurance.
- **Reality check (from Phase 51A platform audit):** even where a pack *exists*, it fired **0×** on the
  benchmarks because domain detection is handled by legacy `domains.py` and the EKL bridge only fills
  `OTHER` roles. So "EXISTS" ≠ "contributes" until the bridge is widened. This is the binding constraint
  on ALL EKL readiness.

**4) Difficulty to author** (effort to a validated pack)
- **Easy:** Retail, Finance (concepts well-understood, data present) · **Medium:** Logistics (fix dates
  first), Supply Chain, Inventory, Asset Mgmt · **Harder:** Procurement, HR, Insurance (author concepts
  *and* source a dataset) · **Hardest to validate:** Manufacturing (pack exists but no representative
  data to prove it).

---

## E. What to author first (CEO recommendation)

| Priority | Domain | Action | Why |
|--:|---|---|---|
| 1 | **Retail (fuel)** | Author `organizations/hpcl/retail` BU pack (liters, ₹/L realisation, fuel-mix, station uptime, loyalty) inheriting core retail | Native data, core revenue, immediate board value |
| 2 | **Logistics (terminal)** | Author `hpcl/terminal` pack (throughput, dwell, congestion, capacity) + **fix gate_traffic dates** | Native data, core operations, unique to HPCL |
| 3 | **Supply Chain / Inventory** | Author supply-chain concepts (supplier, lead time, fill rate) + inventory semi-additive rules over northwind | Strong relational proxy already loads cleanly |
| 4 | **Finance (credit)** | Extend `generic/finance` with lending concepts (exposure, DTI, approval, default) | Pack exists; small data gap |
| 5 | **Asset Mgmt (fleet)** | Author fleet pack over cardekho (asset value, depreciation, residual, disposal age) | Good data; clear HPCL fleet analogue |
| 6 | **Healthcare / Insurance / HR / Procurement / Manufacturing** | Source a clean dataset per §B, then author pack | No data (or weak proxy) today — data-sourcing gated |

**Cross-cutting (the real unlock):** none of these packs will *show up* in generated artifacts until the
EKL bridge is widened to consult knowledge for confident-but-generic concepts (Phase 51A §3.1/§3.2).
Authoring packs and widening the bridge must ship together, or the packs stay dormant.

---

## F. Honest bottom line

- **HPCL-native strength is Retail + Terminal Logistics** — you have real, rich data there, and the
  platform already models them well. Author those two BU packs first; they are 80% of the board value.
- **Supply Chain / Inventory / Finance** are covered by solid *proxy* data (northwind, loans) — good
  enough to author and validate now.
- **Procurement, HR, Insurance, and validated Manufacturing have NO usable data today** — proxies are
  weak or absent. These are **data-sourcing decisions, not engineering tasks**; do not fake them.
- **One data-quality landmine:** `gate_traffic.csv` timestamps are corrupt (year 200000) — must be
  cleaned before it can drive any trend/forecast.
- **Duplicates to remove:** Travel(1/2), cardekho(1), train clean data — same data twice.

*No code was written and no platform behaviour was changed in producing this audit.*
