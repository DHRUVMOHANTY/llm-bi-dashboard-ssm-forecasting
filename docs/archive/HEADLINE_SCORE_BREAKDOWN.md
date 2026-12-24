# Headline Score Breakdown

Complete per-candidate ranking export for all 14 canonical domains (Step 1 — "export every
ranking"). Every row is real, captured live from the unmodified production ranking code (see
methodology in `HEADLINE_RANKING_AUDIT.md`). Columns:

- **Business Objective** — whether the candidate resolves to an authored/derived Executive
  Objective (`executive_business_reasoning.objective_engine`). Reads `unresolved` for every row on
  every domain in this environment: objective resolution requires the EKL Narrative Adapter, which
  is off by default here (see root-cause report).
- **Business Importance** — the real 7-factor `score_business_importance` total (0-100), computed
  exactly as production computes it at real headline-selection time (no decision_package —
  Decision Intelligence has not run yet at that point).
- **Metric Class / Tier** — `executive_metric_intelligence.classify_metric` output and
  `metric_intelligence`'s own 1-4 tier.
- **Trend/Forecast Severity, Risk Severity, Driver Strength, Rec. Strength, Confidence** — real
  values pulled from the live `AnalyticsBundle` (figures/risks/drivers/recommendations_v2) for
  whichever candidates the platform happened to compute them for. `-` means the platform computed
  no such evidence for that candidate at all (not zero — literally absent). None of these five
  columns are read by the actual ranking/selection code today; they are captured here purely to
  test (Steps 5-7) whether they *could* discriminate the ties the current ranking produces.
- **Statistical Score** — `metric_intelligence`'s `importance_score`, the number that decides the
  *initial default* pick before any gate runs.


### HPCL Retail (`retail`)

Final headline: **Revenue**  |  Statistical default: Revenue  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Revenue | unresolved | 35.00 | business | 1 | 5.0 | 45.2 | 0.95 | 180.2 | 0.74 | 0.71 | 124.0 |
| 2 | Marketing Spend | unresolved | 15.50 | business | 1 | 21.5 | - | - | - | - | - | 114.0 |
| 3 | Sales Volume Liters | unresolved | 14.62 | business | 2 | 4.6 | - | - | - | - | - | 89.0 |
| 4 | Average Value per Unit | unresolved | 6.56 | business | 2 | 0.4 | - | - | - | - | - | 82.0 |
| 5 | Customer Satisfaction | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 6 | Realisation Per Litre | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 7 | Station Downtime | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 8 | Station Uptime | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 9 | Anomaly Flag | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Digital Payment Share | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 11 | Gross Margin | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 12 | Record Count | unresolved | 25.44 | structural | 2 | - | 36.0 | - | - | - | 0.75 | 68.0 |

### HPCL Marketing (`marketing`)

Final headline: **Ad Spend**  |  Statistical default: Ad Spend  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Ad Spend | unresolved | 35.00 | business | 1 | 4.6 | 40.0 | 0.92 | 357.6 | 0.68 | 0.72 | 114.0 |
| 2 | Return On Ad Spend | unresolved | 15.50 | business | 1 | 4.6 | - | - | - | - | - | 114.0 |
| 3 | Customer Acquisition Cost | unresolved | 14.54 | business | 1 | 13.7 | - | - | - | - | - | 88.0 |
| 4 | Ad Clicks | unresolved | 12.46 | business | 2 | - | - | - | - | - | - | 62.0 |
| 5 | Ad Impressions | unresolved | 12.46 | business | 2 | - | - | - | - | - | - | 62.0 |
| 6 | Brand Awareness | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 7 | Cost Per Click | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 8 | Campaign Conversion Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 9 | Click Through Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Marketing Roi | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 11 | Record Count | unresolved | 25.44 | structural | 2 | - | 36.0 | - | - | - | 0.75 | 68.0 |

### HPCL Pipeline (`pipeline`)

Final headline: **Maintenance Cost**  |  Statistical default: Maintenance Cost  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Maintenance Cost | unresolved | 34.76 | business | 1 | 8.4 | 28.9 | 0.95 | 136.4 | 0.74 | 0.77 | 97.0 |
| 2 | Energy Consumption | unresolved | 14.14 | business | 2 | 7.2 | - | - | - | - | - | 83.0 |
| 3 | Pipeline Throughput | unresolved | 13.42 | business | 2 | 2.3 | - | - | - | - | - | 74.0 |
| 4 | Inspection Compliance | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 5 | Pipeline Downtime | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 6 | Pressure | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 7 | Pump Efficiency | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 8 | Flow Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 9 | Leak Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Pipeline Loss | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 11 | Pipeline Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 12 | Record Count | unresolved | 25.44 | structural | 2 | - | 36.0 | - | - | - | 0.75 | 68.0 |

### HPCL LPG (`lpg`)

Final headline: **Dispatch Volume**  |  Statistical default: Record Count  |  Hierarchy override fired: True -> Dispatch Volume

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Dispatch Volume | unresolved | 11.34 | operational | 3 | 6.6 | - | - | - | - | - | 48.0 |
| 2 | Customer Complaints | unresolved | 2.40 | operational | 4 | 1.9 | - | - | - | - | - | 30.0 |
| 3 | Cylinder Turnaround Time | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 4 | Delivery Time | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 5 | On Time Delivery | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 6 | Cylinder Loss | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 7 | Cylinder Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 8 | Plant Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 9 | Quality Pass Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Truck Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 11 | Record Count | unresolved | 37.44 | structural | 2 | 3.3 | 36.0 | 0.92 | 566.7 | 0.68 | 0.75 | 68.0 |

### Supply Chain (`supply_chain`)

Final headline: **Carrying Cost**  |  Statistical default: Carrying Cost  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Carrying Cost | unresolved | 22.04 | business | 1 | 4.8 | 29.3 | - | 147.2 | 0.42 | 0.76 | 88.0 |
| 2 | Transportation Cost | unresolved | 14.54 | business | 1 | 9.0 | - | - | - | - | - | 88.0 |
| 3 | Demand Forecast Accuracy | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 4 | On Time Delivery | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 5 | Otif | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 6 | Backorder Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 7 | Order Fill Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 8 | Stockout Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 9 | Warehouse Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Inventory Days | unresolved | 2.08 | operational | 4 | - | - | - | - | - | - | 26.0 |
| 11 | Inventory Turnover | unresolved | 2.08 | operational | 4 | - | - | - | - | - | - | 26.0 |
| 12 | Record Count | unresolved | 25.44 | structural | 2 | 3.3 | 36.0 | - | - | - | 0.75 | 68.0 |

### CRM (`crm`)

Final headline: **Customer Lifetime Value**  |  Statistical default: Record Count  |  Hierarchy override fired: True -> Customer Lifetime Value

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Customer Lifetime Value | unresolved | 12.46 | business | 2 | 11.2 | - | - | - | - | - | 62.0 |
| 2 | Customer Satisfaction | unresolved | 2.40 | operational | 4 | 0.3 | - | - | - | - | - | 30.0 |
| 3 | Net Promoter Score | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 4 | Complaint Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 5 | Conversion Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 6 | Cross Sell Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 7 | Customer Churn Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 8 | Customer Retention Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 9 | Lead Conversion | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Sales Win Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 11 | Upsell Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 12 | Record Count | unresolved | 37.44 | structural | 2 | 3.3 | 36.0 | 0.92 | 335.1 | 0.68 | 0.75 | 68.0 |

### Finance (`finance`)

Final headline: **Revenue**  |  Statistical default: Revenue  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Revenue | unresolved | 23.00 | business | 1 | 2.4 | 39.2 | - | - | 0.45 | 0.73 | 129.0 |
| 2 | Net Income | unresolved | 15.50 | business | 1 | 1.6 | - | - | - | - | - | 128.0 |
| 3 | Revenue Growth | unresolved | 15.50 | business | 1 | 13.4 | - | - | - | - | - | 128.0 |
| 4 | Operating Profit | unresolved | 15.50 | business | 1 | - | - | - | - | - | - | 124.0 |
| 5 | Margin % | unresolved | 6.16 | business | 2 | 1.3 | - | - | - | - | - | 77.0 |
| 6 | Roce | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 7 | Ebitda Margin | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 8 | Net Profit Margin | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 9 | Operating Margin | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Record Count | unresolved | 25.44 | structural | 2 | - | 36.0 | - | - | - | 0.75 | 68.0 |

### HR (`hr`)

Final headline: **Payroll Cost**  |  Statistical default: Payroll Cost  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Payroll Cost | unresolved | 34.04 | business | 1 | 11.9 | 44.2 | 0.86 | 66.9 | 0.56 | 0.71 | 88.0 |
| 2 | Cost Per Hire | unresolved | 2.40 | operational | 4 | 1.2 | - | - | - | - | - | 30.0 |
| 3 | Employee Engagement Score | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 4 | Performance Rating | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 5 | Productivity Index | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 6 | Time To Hire | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 7 | Training Hours | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 8 | Absenteeism Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 9 | Employee Attrition Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Employee Retention Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 11 | Offer Acceptance Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 12 | Record Count | unresolved | 25.44 | structural | 2 | 3.3 | 36.0 | - | - | - | 0.75 | 68.0 |

### Northwind (`northwind`)

Final headline: **Revenue**  |  Statistical default: Revenue  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Revenue | unresolved | 23.00 | executive | 1 | 0.3 | 15.2 | - | - | - | 0.95 | 138.0 |
| 2 | Order Count | unresolved | 25.44 | business | 2 | - | 13.1 | - | - | - | 0.93 | 68.0 |
| 3 | Product Count | unresolved | 25.44 | business | 2 | - | 0.0 | - | - | - | 1.00 | 68.0 |
| 4 | Customer Count | unresolved | 10.44 | business | 2 | 0.0 | - | - | - | - | - | 68.0 |
| 5 | Average Value per Unit | unresolved | 6.96 | business | 2 | 0.3 | - | - | - | - | - | 87.0 |
| 6 | Quantity | unresolved | 12.14 | operational | 3 | - | - | - | - | - | - | 58.0 |
| 7 | Freight | unresolved | 11.34 | operational | 3 | - | - | - | - | - | - | 48.0 |
| 8 | Order Detail Unit Price | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 9 | Product Unit Price | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 10 | Units On Order | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 11 | Discount | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 12 | Reorder Level | unresolved | 2.08 | operational | 4 | - | - | - | - | - | - | 26.0 |
| 13 | Units In Stock | unresolved | 2.08 | operational | 4 | - | - | - | - | - | - | 26.0 |
| 14 | Record Count | unresolved | 25.44 | structural | 2 | - | 12.8 | - | - | - | 0.95 | 68.0 |
| 15 | Supplier Count | unresolved | 3.52 | structural | 3 | - | - | - | - | - | - | 44.0 |

### Chinook (`chinook`)

Final headline: **Customer Count**  |  Statistical default: Customer Count  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Customer Count | unresolved | 25.44 | business | 2 | 2.1 | 5.0 | - | - | 0.34 | 0.97 | 68.0 |
| 2 | Total | unresolved | 12.46 | business | 2 | 3.7 | - | - | - | - | - | 62.0 |
| 3 | Invoice Line Unit Price | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 4 | Track Unit Price | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 5 | Record Count | unresolved | 25.44 | structural | 2 | 2.4 | 4.9 | - | - | - | 0.97 | 68.0 |

### Superstore (`superstore`)

Final headline: **Sales**  |  Statistical default: Sales  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Sales | unresolved | 20.00 | business | 1 | - | - | 0.35 | - | - | 0.00 | 130.0 |
| 2 | Profit | unresolved | 8.00 | business | 1 | - | - | - | - | - | - | 119.0 |
| 3 | Average Value per Unit | unresolved | 6.96 | business | 2 | - | - | - | - | - | - | 87.0 |
| 4 | Margin % | unresolved | 6.00 | business | 2 | - | - | - | - | - | - | 75.0 |
| 5 | Quantity | unresolved | 4.64 | operational | 3 | - | - | - | - | - | - | 58.0 |
| 6 | Discount | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 7 | Record Count | unresolved | 10.44 | structural | 2 | - | - | - | - | - | 0.00 | 68.0 |

### Manufacturing (`manufacturing`)

Final headline: **Machine Availability**  |  Statistical default: Record Count  |  Hierarchy override fired: True -> Machine Availability

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Changeover Time | unresolved | 2.40 | operational | 4 | 3.5 | - | - | - | - | - | 30.0 |
| 2 | Machine Availability | unresolved | 2.40 | operational | 4 | 1.2 | - | - | - | - | - | 30.0 |
| 3 | Machine Mtbf | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 4 | Machine Mttr | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 5 | Machine Performance | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 6 | Oee | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 7 | Production Attainment | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 8 | Production Cycle Time | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 9 | Production Schedule Adherence | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 10 | Unplanned Downtime | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 11 | Capacity Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 12 | Defect Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 13 | First Pass Yield | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 14 | Line Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 15 | Machine Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 16 | Production Yield | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 17 | Quality Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 18 | Rework Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 19 | Scrap Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 20 | Wip Inventory Turns | unresolved | 2.08 | operational | 4 | - | - | - | - | - | - | 26.0 |
| 21 | Record Count | unresolved | 37.44 | structural | 2 | 3.3 | 36.0 | 0.95 | 333.3 | 0.74 | 0.75 | 68.0 |

### Logistics (`logistics`)

Final headline: **Freight Spend**  |  Statistical default: Freight Spend  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Freight Spend | unresolved | 23.00 | business | 1 | 1.5 | 40.4 | - | - | 0.45 | 0.70 | 123.0 |
| 2 | Shipment Volume | unresolved | 12.46 | business | 2 | 6.6 | - | - | - | - | - | 62.0 |
| 3 | Average Delivery Time | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 4 | Carrier Performance Score | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 5 | Cost Per Shipment | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 6 | Pickup To Delivery Time | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 7 | Route Efficiency | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 8 | Transit Time | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 9 | Damage Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 10 | Delivery Success Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 11 | Goods Turnover Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 12 | Hub Utilization | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 13 | Load Fill Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 14 | Perfect Delivery Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 15 | Return Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 16 | Shipment Loss Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 17 | Shipment On Time Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 18 | Vehicle Utilization Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 19 | Record Count | unresolved | 25.44 | structural | 2 | 3.3 | 36.0 | - | - | - | 0.75 | 68.0 |

### SaaS (`saas`)

Final headline: **Mrr**  |  Statistical default: Mrr  |  Hierarchy override fired: False

| Rank | Metric | Business Objective | Business Importance | Metric Class | Tier | Trend Sev. | Forecast Sev. | Risk Sev. | Driver Str. | Rec. Str. | Confidence | Statistical Score |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Mrr | unresolved | 35.00 | business | 1 | 8.9 | 33.4 | 0.95 | 132.5 | 0.74 | 0.74 | 129.0 |
| 2 | Arr | unresolved | 15.50 | business | 1 | 8.9 | - | - | - | - | - | 128.0 |
| 3 | Contraction Mrr | unresolved | 15.50 | business | 1 | 3.8 | - | - | - | - | - | 128.0 |
| 4 | Expansion Mrr | unresolved | 15.50 | business | 1 | - | - | - | - | - | - | 128.0 |
| 5 | Saas Ltv | unresolved | 15.50 | business | 1 | - | - | - | - | - | - | 128.0 |
| 6 | Bookings | unresolved | 14.14 | business | 2 | - | - | - | - | - | - | 83.0 |
| 7 | ARPU | unresolved | 5.84 | business | 2 | 5.4 | - | - | - | - | - | 73.0 |
| 8 | Cac Payback Period | unresolved | 11.34 | operational | 3 | - | - | - | - | - | - | 48.0 |
| 9 | Saas Cac | unresolved | 11.34 | operational | 3 | - | - | - | - | - | - | 48.0 |
| 10 | Grr | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 11 | Nrr | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 12 | Product Stickiness | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 13 | Support Resolution Time | unresolved | 2.40 | operational | 4 | - | - | - | - | - | - | 30.0 |
| 14 | Activation Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 15 | Feature Adoption Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 16 | Logo Churn Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 17 | Renewal Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 18 | Revenue Churn Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 19 | Trial Conversion Rate | unresolved | 2.24 | operational | 4 | - | - | - | - | - | - | 28.0 |
| 20 | Record Count | unresolved | 25.52 | structural | 2 | - | 36.0 | - | - | - | 0.75 | 69.0 |

---

## Reconstructed Top-5 + mechanical defeat reasons (Step 2), full data

See methodology note in HEADLINE_RANKING_AUDIT.md — rank 1 verified against real production output on all 14 domains; ranks 2-5 use the gate comparator generalized for exposition.

### retail — final headline: **Revenue**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Revenue | business | 1 | 124.0 | 35.00 |
| 2 | Marketing Spend | business | 1 | 114.0 | 15.50 |
| 3 | Sales Volume Liters | business | 2 | 89.0 | 14.62 |
| 4 | Average Value per Unit | business | 2 | 82.0 | 6.56 |
| 5 | Customer Satisfaction | operational | 4 | 30.0 | 2.40 |

**Why each rank defeated the next:**

- **Revenue** beat **Marketing Spend**: business_importance_score 35.00 > 15.50 (Δ=19.50)
- **Marketing Spend** beat **Sales Volume Liters**: business_importance_score 15.50 > 14.62 (Δ=0.88)
- **Sales Volume Liters** beat **Average Value per Unit**: business_importance_score 14.62 > 6.56 (Δ=8.06)
- **Average Value per Unit** beat **Customer Satisfaction**: metric_class_order 1 (business) < 2 (operational) — class decided it outright, no score compared

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['Average Value per Unit', 'Marketing Spend', 'Sales Volume Liters']

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### marketing — final headline: **Ad Spend**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Ad Spend | business | 1 | 114.0 | 35.00 |
| 2 | Return On Ad Spend | business | 1 | 114.0 | 15.50 |
| 3 | Customer Acquisition Cost | business | 1 | 88.0 | 14.54 |
| 4 | Ad Clicks | business | 2 | 62.0 | 12.46 |
| 5 | Ad Impressions | business | 2 | 62.0 | 12.46 |

**Why each rank defeated the next:**

- **Ad Spend** beat **Return On Ad Spend**: business_importance_score 35.00 > 15.50 (Δ=19.50)
- **Return On Ad Spend** beat **Customer Acquisition Cost**: business_importance_score 15.50 > 14.54 (Δ=0.96)
- **Customer Acquisition Cost** beat **Ad Clicks**: business_importance_score 14.54 > 12.46 (Δ=2.08)
- **Ad Clicks** beat **Ad Impressions**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Ad Clicks' < 'Ad Impressions')

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['Ad Clicks', 'Ad Impressions', 'Customer Acquisition Cost', 'Return On Ad Spend']

**Score-identical tie clusters inside the eligible pool** (business_importance_score, rounded): {'12.46': ['Ad Impressions', 'Ad Clicks']}

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### pipeline — final headline: **Maintenance Cost**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Maintenance Cost | business | 1 | 97.0 | 34.76 |
| 2 | Energy Consumption | business | 2 | 83.0 | 14.14 |
| 3 | Pipeline Throughput | business | 2 | 74.0 | 13.42 |
| 4 | Inspection Compliance | operational | 4 | 30.0 | 2.40 |
| 5 | Pipeline Downtime | operational | 4 | 30.0 | 2.40 |

**Why each rank defeated the next:**

- **Maintenance Cost** beat **Energy Consumption**: business_importance_score 34.76 > 14.14 (Δ=20.62)
- **Energy Consumption** beat **Pipeline Throughput**: business_importance_score 14.14 > 13.42 (Δ=0.72)
- **Pipeline Throughput** beat **Inspection Compliance**: metric_class_order 1 (business) < 2 (operational) — class decided it outright, no score compared
- **Inspection Compliance** beat **Pipeline Downtime**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Inspection Compliance' < 'Pipeline Downtime')

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['Energy Consumption', 'Pipeline Throughput']

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### lpg — final headline: **Dispatch Volume**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Dispatch Volume | operational | 3 | 48.0 | 11.34 |
| 2 | Customer Complaints | operational | 4 | 30.0 | 2.40 |
| 3 | Cylinder Turnaround Time | operational | 4 | 30.0 | 2.40 |
| 4 | Delivery Time | operational | 4 | 30.0 | 2.40 |
| 5 | On Time Delivery | operational | 4 | 30.0 | 2.40 |

**Why each rank defeated the next:**

- **Dispatch Volume** beat **Customer Complaints**: business_importance_score 11.34 > 2.40 (Δ=8.94)
- **Customer Complaints** beat **Cylinder Turnaround Time**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Customer Complaints' < 'Cylinder Turnaround Time')
- **Cylinder Turnaround Time** beat **Delivery Time**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Cylinder Turnaround Time' < 'Delivery Time')
- **Delivery Time** beat **On Time Delivery**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Delivery Time' < 'On Time Delivery')

**Real production eligibility gate** (default is STRUCTURAL/TECHNICAL — eligible = {EXECUTIVE, BUSINESS, OPERATIONAL} (Sprint 2 widened floor)):
Eligible pool = ['Customer Complaints', 'Cylinder Loss', 'Cylinder Turnaround Time', 'Cylinder Utilization', 'Delivery Time', 'Dispatch Volume', 'On Time Delivery', 'Plant Utilization', 'Quality Pass Rate', 'Truck Utilization']

**Score-identical tie clusters inside the eligible pool** (business_importance_score, rounded): {'2.4': ['Cylinder Turnaround Time', 'Delivery Time', 'On Time Delivery', 'Customer Complaints'], '2.24': ['Cylinder Utilization', 'Plant Utilization', 'Truck Utilization', 'Quality Pass Rate', 'Cylinder Loss']}

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### supply_chain — final headline: **Carrying Cost**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Carrying Cost | business | 1 | 88.0 | 22.04 |
| 2 | Transportation Cost | business | 1 | 88.0 | 14.54 |
| 3 | Demand Forecast Accuracy | operational | 4 | 30.0 | 2.40 |
| 4 | On Time Delivery | operational | 4 | 30.0 | 2.40 |
| 5 | Otif | operational | 4 | 30.0 | 2.40 |

**Why each rank defeated the next:**

- **Carrying Cost** beat **Transportation Cost**: business_importance_score 22.04 > 14.54 (Δ=7.50)
- **Transportation Cost** beat **Demand Forecast Accuracy**: metric_class_order 1 (business) < 2 (operational) — class decided it outright, no score compared
- **Demand Forecast Accuracy** beat **On Time Delivery**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Demand Forecast Accuracy' < 'On Time Delivery')
- **On Time Delivery** beat **Otif**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('On Time Delivery' < 'Otif')

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['Transportation Cost']

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### crm — final headline: **Customer Lifetime Value**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Customer Lifetime Value | business | 2 | 62.0 | 12.46 |
| 2 | Customer Satisfaction | operational | 4 | 30.0 | 2.40 |
| 3 | Net Promoter Score | operational | 4 | 30.0 | 2.40 |
| 4 | Complaint Rate | operational | 4 | 28.0 | 2.24 |
| 5 | Conversion Rate | operational | 4 | 28.0 | 2.24 |

**Why each rank defeated the next:**

- **Customer Lifetime Value** beat **Customer Satisfaction**: metric_class_order 1 (business) < 2 (operational) — class decided it outright, no score compared
- **Customer Satisfaction** beat **Net Promoter Score**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Customer Satisfaction' < 'Net Promoter Score')
- **Net Promoter Score** beat **Complaint Rate**: business_importance_score 2.40 > 2.24 (Δ=0.16)
- **Complaint Rate** beat **Conversion Rate**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Complaint Rate' < 'Conversion Rate')

**Real production eligibility gate** (default is STRUCTURAL/TECHNICAL — eligible = {EXECUTIVE, BUSINESS, OPERATIONAL} (Sprint 2 widened floor)):
Eligible pool = ['Complaint Rate', 'Conversion Rate', 'Cross Sell Rate', 'Customer Churn Rate', 'Customer Lifetime Value', 'Customer Retention Rate', 'Customer Satisfaction', 'Lead Conversion', 'Net Promoter Score', 'Sales Win Rate', 'Upsell Rate']

**Score-identical tie clusters inside the eligible pool** (business_importance_score, rounded): {'2.24': ['Customer Retention Rate', 'Customer Churn Rate', 'Conversion Rate', 'Complaint Rate', 'Sales Win Rate', 'Lead Conversion', 'Upsell Rate', 'Cross Sell Rate'], '2.4': ['Net Promoter Score', 'Customer Satisfaction']}

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### finance — final headline: **Revenue**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Revenue | business | 1 | 129.0 | 23.00 |
| 2 | Net Income | business | 1 | 128.0 | 15.50 |
| 3 | Revenue Growth | business | 1 | 128.0 | 15.50 |
| 4 | Operating Profit | business | 1 | 124.0 | 15.50 |
| 5 | Margin % | business | 2 | 77.0 | 6.16 |

**Why each rank defeated the next:**

- **Revenue** beat **Net Income**: business_importance_score 23.00 > 15.50 (Δ=7.50)
- **Net Income** beat **Revenue Growth**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Net Income' < 'Revenue Growth')
- **Revenue Growth** beat **Operating Profit**: business_importance_score TIED at 15.50 — fell through to statistical importance_score 128.0 > 124.0
- **Operating Profit** beat **Margin %**: business_importance_score 15.50 > 6.16 (Δ=9.34)

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['Margin %', 'Net Income', 'Operating Profit', 'Revenue Growth']

**Score-identical tie clusters inside the eligible pool** (business_importance_score, rounded): {'15.5': ['Operating Profit', 'Net Income', 'Revenue Growth']}

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### hr — final headline: **Payroll Cost**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Payroll Cost | business | 1 | 88.0 | 34.04 |
| 2 | Cost Per Hire | operational | 4 | 30.0 | 2.40 |
| 3 | Employee Engagement Score | operational | 4 | 30.0 | 2.40 |
| 4 | Performance Rating | operational | 4 | 30.0 | 2.40 |
| 5 | Productivity Index | operational | 4 | 30.0 | 2.40 |

**Why each rank defeated the next:**

- **Payroll Cost** beat **Cost Per Hire**: metric_class_order 1 (business) < 2 (operational) — class decided it outright, no score compared
- **Cost Per Hire** beat **Employee Engagement Score**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Cost Per Hire' < 'Employee Engagement Score')
- **Employee Engagement Score** beat **Performance Rating**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Employee Engagement Score' < 'Performance Rating')
- **Performance Rating** beat **Productivity Index**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Performance Rating' < 'Productivity Index')

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = (EMPTY — no candidate could ever contest the default)

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### northwind — final headline: **Revenue**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Revenue | executive | 1 | 138.0 | 23.00 |
| 2 | Order Count | business | 2 | 68.0 | 25.44 |
| 3 | Product Count | business | 2 | 68.0 | 25.44 |
| 4 | Customer Count | business | 2 | 68.0 | 10.44 |
| 5 | Average Value per Unit | business | 2 | 87.0 | 6.96 |

**Why each rank defeated the next:**

- **Revenue** beat **Order Count**: metric_class_order 0 (executive) < 1 (business) — class decided it outright, no score compared
- **Order Count** beat **Product Count**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Order Count' < 'Product Count')
- **Product Count** beat **Customer Count**: business_importance_score 25.44 > 10.44 (Δ=15.00)
- **Customer Count** beat **Average Value per Unit**: business_importance_score 10.44 > 6.96 (Δ=3.48)

**Real production eligibility gate** (default already EXECUTIVE — nothing outranks it by class, no eligible set):
Eligible pool = (EMPTY — no candidate could ever contest the default)

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### chinook — final headline: **Customer Count**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Customer Count | business | 2 | 68.0 | 25.44 |
| 2 | Total | business | 2 | 62.0 | 12.46 |
| 3 | Invoice Line Unit Price | operational | 4 | 30.0 | 2.40 |
| 4 | Track Unit Price | operational | 4 | 30.0 | 2.40 |
| 5 | Record Count | structural | 2 | 68.0 | 25.44 |

**Why each rank defeated the next:**

- **Customer Count** beat **Total**: business_importance_score 25.44 > 12.46 (Δ=12.98)
- **Total** beat **Invoice Line Unit Price**: metric_class_order 1 (business) < 2 (operational) — class decided it outright, no score compared
- **Invoice Line Unit Price** beat **Track Unit Price**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Invoice Line Unit Price' < 'Track Unit Price')
- **Track Unit Price** beat **Record Count**: metric_class_order 2 (operational) < 3 (structural) — class decided it outright, no score compared

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['Total']

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### superstore — final headline: **Sales**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Sales | business | 1 | 130.0 | 20.00 |
| 2 | Profit | business | 1 | 119.0 | 8.00 |
| 3 | Average Value per Unit | business | 2 | 87.0 | 6.96 |
| 4 | Margin % | business | 2 | 75.0 | 6.00 |
| 5 | Quantity | operational | 3 | 58.0 | 4.64 |

**Why each rank defeated the next:**

- **Sales** beat **Profit**: business_importance_score 20.00 > 8.00 (Δ=12.00)
- **Profit** beat **Average Value per Unit**: business_importance_score 8.00 > 6.96 (Δ=1.04)
- **Average Value per Unit** beat **Margin %**: business_importance_score 6.96 > 6.00 (Δ=0.96)
- **Margin %** beat **Quantity**: metric_class_order 1 (business) < 2 (operational) — class decided it outright, no score compared

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['Average Value per Unit', 'Margin %', 'Profit']

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### manufacturing — final headline: **Machine Availability**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Changeover Time | operational | 4 | 30.0 | 2.40 |
| 2 | Machine Availability | operational | 4 | 30.0 | 2.40 |
| 3 | Machine Mtbf | operational | 4 | 30.0 | 2.40 |
| 4 | Machine Mttr | operational | 4 | 30.0 | 2.40 |
| 5 | Machine Performance | operational | 4 | 30.0 | 2.40 |

**Why each rank defeated the next:**

- **Changeover Time** beat **Machine Availability**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Changeover Time' < 'Machine Availability')
- **Machine Availability** beat **Machine Mtbf**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Machine Availability' < 'Machine Mtbf')
- **Machine Mtbf** beat **Machine Mttr**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Machine Mtbf' < 'Machine Mttr')
- **Machine Mttr** beat **Machine Performance**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Machine Mttr' < 'Machine Performance')

**Real production eligibility gate** (default is STRUCTURAL/TECHNICAL — eligible = {EXECUTIVE, BUSINESS, OPERATIONAL} (Sprint 2 widened floor)):
Eligible pool = ['Capacity Utilization', 'Changeover Time', 'Defect Rate', 'First Pass Yield', 'Line Utilization', 'Machine Availability', 'Machine Mtbf', 'Machine Mttr', 'Machine Performance', 'Machine Utilization', 'Oee', 'Production Attainment', 'Production Cycle Time', 'Production Schedule Adherence', 'Production Yield', 'Quality Rate', 'Rework Rate', 'Scrap Rate', 'Unplanned Downtime', 'Wip Inventory Turns']

**Score-identical tie clusters inside the eligible pool** (business_importance_score, rounded): {'2.4': ['Oee', 'Machine Availability', 'Machine Performance', 'Production Cycle Time', 'Unplanned Downtime', 'Machine Mtbf', 'Machine Mttr', 'Production Schedule Adherence', 'Production Attainment', 'Changeover Time'], '2.24': ['Quality Rate', 'Production Yield', 'Scrap Rate', 'Defect Rate', 'Rework Rate', 'Machine Utilization', 'Line Utilization', 'Capacity Utilization', 'First Pass Yield']}

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### logistics — final headline: **Freight Spend**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Freight Spend | business | 1 | 123.0 | 23.00 |
| 2 | Shipment Volume | business | 2 | 62.0 | 12.46 |
| 3 | Average Delivery Time | operational | 4 | 30.0 | 2.40 |
| 4 | Carrier Performance Score | operational | 4 | 30.0 | 2.40 |
| 5 | Cost Per Shipment | operational | 4 | 30.0 | 2.40 |

**Why each rank defeated the next:**

- **Freight Spend** beat **Shipment Volume**: business_importance_score 23.00 > 12.46 (Δ=10.54)
- **Shipment Volume** beat **Average Delivery Time**: metric_class_order 1 (business) < 2 (operational) — class decided it outright, no score compared
- **Average Delivery Time** beat **Carrier Performance Score**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Average Delivery Time' < 'Carrier Performance Score')
- **Carrier Performance Score** beat **Cost Per Shipment**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Carrier Performance Score' < 'Cost Per Shipment')

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['Shipment Volume']

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.

### saas — final headline: **Mrr**

| Rank | Metric | Class | Tier | Statistical Score | Business Importance Score |
|---|---|---|---|---|---|
| 1 | Mrr | business | 1 | 129.0 | 35.00 |
| 2 | Arr | business | 1 | 128.0 | 15.50 |
| 3 | Contraction Mrr | business | 1 | 128.0 | 15.50 |
| 4 | Expansion Mrr | business | 1 | 128.0 | 15.50 |
| 5 | Saas Ltv | business | 1 | 128.0 | 15.50 |

**Why each rank defeated the next:**

- **Mrr** beat **Arr**: business_importance_score 35.00 > 15.50 (Δ=19.50)
- **Arr** beat **Contraction Mrr**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Arr' < 'Contraction Mrr')
- **Contraction Mrr** beat **Expansion Mrr**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Contraction Mrr' < 'Expansion Mrr')
- **Expansion Mrr** beat **Saas Ltv**: business_importance_score AND importance_score both tied — fell through to alphabetical name order ('Expansion Mrr' < 'Saas Ltv')

**Real production eligibility gate** (default is BUSINESS — eligible = {EXECUTIVE, BUSINESS} only (Operational categorically excluded, regardless of score)):
Eligible pool = ['ARPU', 'Arr', 'Bookings', 'Contraction Mrr', 'Expansion Mrr', 'Saas Ltv']

**Score-identical tie clusters inside the eligible pool** (business_importance_score, rounded): {'15.5': ['Arr', 'Saas Ltv', 'Expansion Mrr', 'Contraction Mrr']}

**Sensitivity**: no single-factor weight change up to +100% flips the top-2 eligible order.