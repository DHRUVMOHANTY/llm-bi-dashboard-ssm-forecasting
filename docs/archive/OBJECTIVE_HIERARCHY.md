# Objective Hierarchy Report — Phase 69, Modules 1 & 2

## Module 1 — Executive Objectives

Two sources, both deterministic:

1. **Authored** — a pack's own `narratives.json` `executive_objectives` block. Authored this
   phase, with the mission's own literal objective names, for the 5 domains the mission explicitly
   named:

   | Domain | Objectives (id → primary KPIs) |
   |---|---|
   | HR | Reduce Attrition → employee_attrition_rate · Retain Talent → employee_retention_rate, employee_engagement_score · Improve Workforce Capability → learning_effectiveness, training_completion_rate, performance_rating · Increase Productivity → productivity_index, workforce_utilization · Hire Efficiently → time_to_hire, cost_per_hire, recruitment_conversion_rate |
   | CRM | Increase Customer Lifetime Value → customer_lifetime_value · Reduce Churn → customer_churn_rate · Improve Retention → customer_retention_rate, customer_satisfaction · Acquire Customers → customer_acquisition, conversion_rate, lead_conversion |
   | Marketing | Increase ROAS → return_on_ad_spend · Reduce CAC → customer_acquisition_cost · Improve Conversion → campaign_conversion_rate, marketing_lead_conversion · Grow Pipeline → marketing_qualified_leads, sales_qualified_leads |
   | Manufacturing | Improve OEE → oee · Reduce Downtime → unplanned_downtime · Improve Quality → quality_rate, defect_rate, scrap_rate · Increase Throughput → production_throughput |
   | Finance | Improve Profitability → gross_profit · Improve Liquidity → account_balance · Reduce Cost → cost, budget_variance · Protect Margin → gross_margin |

   Finance's pack had NO `narratives.json` at all before this phase (only `ontology.json`) — one
   was created with just `domain` + `executive_objectives`, nothing else fabricated.

2. **Derived** (every other domain — Retail, Pipeline, LPG, Supply Chain, Northwind, Chinook,
   Superstore, Logistics, SaaS) — a small, domain-general `concept_role → objective label` map
   (`revenue`→"Grow Revenue", `cost`→"Reduce Cost", `profit`→"Improve Profitability",
   `margin`→"Protect Margin", `retention`→"Retain Customers", `utilization`→"Improve Utilization",
   `throughput`→"Increase Throughput", `outcome`→"Improve Conversion", etc. — 14 roles mapped, see
   `executive_business_reasoning/objective_engine.py::_ROLE_OBJECTIVE`), grouping each domain's
   OWN measure concepts by role and keeping the top-3 by authored importance as that objective's
   primary KPIs. Verified live: HR's own derivation (before the authored block would have applied)
   correctly produced "Retain Customers" → `[employee_attrition_rate, employee_retention_rate]` —
   the same KPIs the mission's own "Retain Talent" objective names, confirming the generic fallback
   converges on the same answer the hand-authored version gives, just with a more generic label.

## Module 2 — KPI Priority Hierarchy

Primary/Secondary/Supporting/Diagnostic, DERIVED from the same authored `importance` float every
other engine already reads — no second, parallel scale (the v2.0 audit's own explicit conclusion:
a parallel ordering construct on top of an already-consulted scalar recreates the "multiple
competing ranking systems" anti-pattern v2.0 fixed). Boundaries reuse
`executive_metric_intelligence.classifier`'s own `_EXEC_IMPORTANCE` (0.75) / `_BUSINESS_IMPORTANCE`
(0.55) constants for the Primary/Secondary split, so this hierarchy can never disagree with the
headline gate about where the line sits; Supporting/Diagnostic split at 0.40 (new this phase, no
existing constant to reuse — there was no third tier anywhere upstream).

**Live-verified** (real HR pack): Employee Attrition Rate (importance 0.85) → `primary`; Payroll
Cost (importance 0.65) → `secondary` — directly reproducing the exact ranking v2.0's headline fix
established, now expressed in the mission's own 4-tier vocabulary.

## What was not done

No hand-authored, EXPLICITLY ORDERED priority list per domain beyond the derived tier (e.g. "1.
Attrition, 2. Retention, 3. Engagement…") — the same reasoning as v2.0's `DOMAIN_ANALYTICS_QUALITY_
REPORT.md`: the authored importance score, once genuinely consulted, already produces the desired
ordering within each tier; a further explicit sequence would be a second representation of the same
fact, not new information.
