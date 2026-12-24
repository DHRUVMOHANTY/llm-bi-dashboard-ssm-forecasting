# KPI Evidence Matrix

Full per-candidate evidence export for all 14 canonical domains, before and after the Evidence
Coverage Sprint's additive changes (Step 4). Every row is real, captured live from the running
platform (`aibi_backend`) — before = the unmodified pre-sprint engine, after = the same engine
with `evidence_coverage/` wired in additively (see EVIDENCE_ROOT_CAUSE.md for the architecture).

**Headline (the ranking output) is reported per domain and is UNCHANGED on all 14/14 domains** —
this sprint's hard "ranking behaviour UNCHANGED" constraint is met, verified by direct comparison,
not assumption.

Columns:
- **Forecast** — whether a renderable forecast exists for this candidate (before: only the
  historical narrow selection; after: the expanded evidence-coverage pass).
- **Risk / Driver / Rec** — count of risks/drivers/recommendations generated for this candidate.
- **Objective** — Business Objective resolution status. `unresolved` for every row before AND
  after — Step 4 deliberately did not touch this (see Step 5 investigation in
  EVIDENCE_ROOT_CAUSE.md: it is gated by the EKL Narrative Adapter, off by default, and flipping
  it would violate the ranking-unchanged constraint since it also feeds `classify_metric`).
- **Cross-domain / EKL priority / Biz criticality** — the 3 `score_business_importance`
  components most relevant to "is this candidate substantively evidenced," carried over unchanged
  from the Headline Ranking Audit's own capture (ranking itself was not touched this sprint).


### HPCL Retail (`retail`)

Headline: **Revenue** (before) / **Revenue** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Sales Volume Liters | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Revenue | Y->Y | Y->2 | Y->5 | Y->2 | unresolved | 0.0 | 0.0 | 0.0 |
| Realisation Per Litre | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Gross Margin | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Station Uptime | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Station Downtime | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Marketing Spend | N->Y | N->2 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Digital Payment Share | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Customer Satisfaction | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Anomaly Flag | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->2 | N->5 | N->2 | unresolved | 5.0 | 0.0 | 0.0 |
| Average Value per Unit | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |

### HPCL Marketing (`marketing`)

Headline: **Ad Spend** (before) / **Ad Spend** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Ad Spend | Y->Y | Y->1 | Y->4 | Y->2 | unresolved | 0.0 | 0.0 | 0.0 |
| Ad Impressions | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Ad Clicks | N->Y | N->1 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Click Through Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Return On Ad Spend | N->Y | N->2 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Customer Acquisition Cost | N->Y | N->2 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Campaign Conversion Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Marketing Roi | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Cost Per Click | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Brand Awareness | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->2 | N->5 | N->2 | unresolved | 5.0 | 0.0 | 0.0 |

### HPCL Pipeline (`pipeline`)

Headline: **Maintenance Cost** (before) / **Maintenance Cost** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Pipeline Throughput | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Flow Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Pressure | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Pipeline Loss | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Leak Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Pipeline Downtime | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Pipeline Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Energy Consumption | N->Y | N->1 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Pump Efficiency | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Inspection Compliance | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Maintenance Cost | Y->Y | Y->2 | Y->5 | Y->2 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->1 | N->5 | N->2 | unresolved | 5.0 | 0.0 | 0.0 |

### HPCL LPG (`lpg`)

Headline: **Dispatch Volume** (before) / **Dispatch Volume** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Dispatch Volume | N->Y | N->0 | N->3 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Cylinder Turnaround Time | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Cylinder Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Delivery Time | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| On Time Delivery | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Plant Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Truck Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Quality Pass Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Customer Complaints | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Cylinder Loss | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | Y->1 | Y->4 | Y->2 | unresolved | 5.0 | 0.0 | 0.0 |

### Supply Chain (`supply_chain`)

Headline: **Carrying Cost** (before) / **Carrying Cost** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Inventory Turnover | N->Y | N->0 | N->3 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Inventory Days | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Order Fill Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Otif | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| On Time Delivery | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Transportation Cost | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Warehouse Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Backorder Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Demand Forecast Accuracy | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Stockout Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Carrying Cost | Y->Y | N->0 | Y->3 | Y->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->1 | N->4 | N->2 | unresolved | 5.0 | 0.0 | 0.0 |

### CRM (`crm`)

Headline: **Customer Lifetime Value** (before) / **Customer Lifetime Value** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Customer Retention Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Customer Churn Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Net Promoter Score | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Customer Satisfaction | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Customer Lifetime Value | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Conversion Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Complaint Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Sales Win Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Lead Conversion | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Upsell Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Cross Sell Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | Y->1 | Y->4 | Y->2 | unresolved | 5.0 | 0.0 | 0.0 |

### Finance (`finance`)

Headline: **Revenue** (before) / **Revenue** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Revenue | Y->Y | N->0 | N->0 | Y->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Operating Profit | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Net Income | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Operating Margin | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Ebitda Margin | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Net Profit Margin | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Revenue Growth | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Roce | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->1 | N->4 | N->2 | unresolved | 5.0 | 0.0 | 0.0 |
| Margin % | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |

### HR (`hr`)

Headline: **Payroll Cost** (before) / **Payroll Cost** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Employee Attrition Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Employee Retention Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Employee Engagement Score | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Time To Hire | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Training Hours | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Performance Rating | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Absenteeism Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Payroll Cost | Y->Y | Y->2 | Y->4 | Y->2 | unresolved | 0.0 | 0.0 | 0.0 |
| Cost Per Hire | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Offer Acceptance Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Productivity Index | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->1 | N->4 | N->2 | unresolved | 5.0 | 0.0 | 0.0 |

### Northwind (`northwind`)

Headline: **Revenue** (before) / **Revenue** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Order Detail Unit Price | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Quantity | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Discount | N->Y | N->1 | N->0 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Revenue | Y->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->0 | N->0 | N->0 | unresolved | 5.0 | 0.0 | 0.0 |
| Order Count | Y->Y | N->0 | N->0 | N->0 | unresolved | 5.0 | 0.0 | 0.0 |
| Product Count | Y->Y | N->0 | N->0 | N->0 | unresolved | 5.0 | 0.0 | 0.0 |
| Customer Count | N->Y | N->0 | N->0 | N->0 | unresolved | 5.0 | 0.0 | 0.0 |
| Supplier Count | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Freight | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Product Unit Price | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Units In Stock | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Units On Order | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Reorder Level | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Average Value per Unit | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |

### Chinook (`chinook`)

Headline: **Customer Count** (before) / **Customer Count** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Total | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->0 | N->0 | N->1 | unresolved | 5.0 | 0.0 | 0.0 |
| Customer Count | Y->Y | N->0 | N->0 | Y->1 | unresolved | 5.0 | 0.0 | 0.0 |
| Invoice Line Unit Price | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Track Unit Price | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |

### Superstore (`superstore`)

Headline: **Sales** (before) / **Sales** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Sales | N->N | Y->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Quantity | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Discount | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Profit | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | N->N | N->1 | N->0 | N->0 | unresolved | 5.0 | 0.0 | 0.0 |
| Margin % | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Average Value per Unit | N->N | N->1 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |

### Manufacturing (`manufacturing`)

Headline: **Machine Availability** (before) / **Machine Availability** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Oee | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Machine Availability | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Machine Performance | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Quality Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Production Yield | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Scrap Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Defect Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Rework Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Production Cycle Time | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Machine Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Line Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Capacity Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Unplanned Downtime | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Machine Mtbf | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Machine Mttr | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Production Schedule Adherence | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Production Attainment | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Wip Inventory Turns | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| First Pass Yield | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Changeover Time | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | Y->1 | Y->4 | Y->2 | unresolved | 5.0 | 0.0 | 0.0 |

### Logistics (`logistics`)

Headline: **Freight Spend** (before) / **Freight Spend** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Shipment On Time Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Delivery Success Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Vehicle Utilization Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Route Efficiency | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Shipment Volume | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Freight Spend | Y->Y | N->0 | N->0 | Y->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Cost Per Shipment | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Transit Time | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Average Delivery Time | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Hub Utilization | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Carrier Performance Score | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Damage Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Shipment Loss Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Return Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Goods Turnover Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Perfect Delivery Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Load Fill Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Pickup To Delivery Time | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->2 | N->5 | N->2 | unresolved | 5.0 | 0.0 | 0.0 |

### SaaS (`saas`)

Headline: **Mrr** (before) / **Mrr** (after) — UNCHANGED

| Metric | Forecast (before->after) | Risk (b->a) | Driver (b->a) | Rec (b->a) | Objective | Cross-domain | EKL priority | Biz criticality |
|---|---|---|---|---|---|---|---|---|
| Mrr | Y->Y | Y->3 | Y->5 | Y->2 | unresolved | 0.0 | 0.0 | 0.0 |
| Arr | N->Y | N->2 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Bookings | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Saas Cac | N->Y | N->2 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Saas Ltv | N->Y | N->2 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Cac Payback Period | N->Y | N->2 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Nrr | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Grr | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Logo Churn Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Revenue Churn Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Expansion Mrr | N->Y | N->2 | N->5 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Contraction Mrr | N->Y | N->1 | N->4 | N->1 | unresolved | 0.0 | 0.0 | 0.0 |
| Renewal Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Trial Conversion Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Activation Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Feature Adoption Rate | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Product Stickiness | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Support Resolution Time | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |
| Record Count | Y->Y | N->2 | N->5 | N->2 | unresolved | 5.0 | 0.0 | 0.0 |
| ARPU | N->Y | N->0 | N->0 | N->0 | unresolved | 0.0 | 0.0 | 0.0 |