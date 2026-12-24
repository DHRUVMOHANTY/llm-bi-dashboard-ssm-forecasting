# Executive Language Guide — v1.2 (Task 7)

A reference for the domain-aware phrasing introduced this phase (`executive_narrative/
domain_language.py`, `executive_narrative/evidence_language.py`, `execution_intelligence/
monitoring.py`). Business language must match available evidence — never a generic template, and
never a claim the data doesn't support.

## Replacing "Growth Engine" — the mission's own worked example

`"Build a new growth engine"` was the canonical `strategic_stagnation` decision text for **every**
domain — SaaS jargon fired on HR, Finance, Manufacturing, Supply Chain alike. Now resolved from
the detected domain and (where possible) the specific metric:

| Domain | Metric keyword | Phrase |
|---|---|---|
| HR | payroll | Conduct a Compensation Review |
| HR | attrition / retention | Launch a Retention Program |
| HR | hiring / vacancy | Launch a Recruitment Strategy |
| HR | training | Launch a Training Initiative |
| HR | engagement | Launch an Employee Engagement Program |
| HR | productivity | Launch a Productivity Improvement Program |
| HR | (no match) | Launch a Hiring and Retention Initiative |
| Finance | margin | Identify a New Margin Improvement Lever |
| Finance | cash | Launch a Working Capital Initiative |
| Finance | revenue | Pursue a New Revenue Initiative |
| Finance | (no match) | Identify a New Revenue or Margin Lever |
| Marketing | CAC | Improve Customer Acquisition Efficiency |
| Marketing | ROAS | Reallocate Spend to Higher-ROAS Channels |
| Marketing | conversion | Launch a Conversion Optimisation Initiative |
| Marketing | (no match) | Launch a New Campaign Strategy |
| Supply Chain | OTIF | Launch an On-Time-In-Full Improvement Program |
| Supply Chain | inventory | Launch an Inventory Optimisation Initiative |
| Supply Chain | (no match) | Launch a Supply Chain Resilience Initiative |
| Manufacturing | OEE | Launch an OEE Improvement Program |
| Manufacturing | downtime | Launch a Downtime Reduction Program |
| Manufacturing | yield | Launch a Yield Improvement Initiative |
| Manufacturing | quality | Launch a Quality Improvement Initiative |
| Manufacturing | (no match) | Launch a Production Improvement Program |
| CRM | churn / CLV | Launch a Customer Retention / Lifetime Value Initiative |
| SaaS | churn / MRR / ARR | Launch a Retention and Expansion / Recurring Revenue Growth Initiative |
| Retail | inventory / sales | Launch an Inventory Optimisation / Merchandising Initiative |
| Logistics | delivery / freight | Launch a Delivery Performance / Freight Cost Reduction Initiative |
| Any unrecognised domain | — | Launch a Targeted Improvement Initiative for {metric} — concrete, never jargon |

Same map covers the execution-plan lead action (`execution_intelligence/planner.py`) so the
Leadership Decision, the presentation's decision slide, and the 90-day action plan all name the
same initiative — one domain signal, every consumer.

## Replacing "New Customer Acquisition" as a universal success metric

`execution_intelligence/monitoring.py::success_metrics()`'s `strategic_stagnation` leading
indicator was hardcoded to "New customer acquisition" — correct for Marketing/CRM/SaaS/Retail,
nonsensical everywhere else:

| Domain | Leading indicator |
|---|---|
| HR | New hires / vacancy fill rate |
| Finance | New revenue or margin initiatives launched |
| Marketing / CRM / SaaS / Retail | New customer acquisition |
| Supply Chain | Inventory turnover improvement initiatives |
| Logistics | On-time delivery improvement initiatives |
| Manufacturing | Process / yield improvement initiatives launched |
| Unrecognised domain | New initiative activity |

## Replacing "Capability Plateau" — Task 1's evidence gate, in language terms

The mission's own bad/good pair:

> BAD: Payroll Cost increased. → Capability improved.
> GOOD: Payroll Cost increased. Evidence supports increased labour expenditure. Current data
> cannot determine whether this reflects headcount growth, salary inflation, overtime, or
> workforce capability.

Found live, near-verbatim, as the actual bug: HR's headline read "Workforce Health And Capability
Has Plateaued" while the root-cause summary honestly said no reliable cause exists. Fixed by
`executive_narrative/evidence_language.py`'s `needs_downgrade()` — see
`BUSINESS_ANALYTICS_REFINEMENT_REPORT.md` Task 1 for the mechanism. The replacement headline and
position now read:

> "Payroll Cost Has Plateaued." / "Payroll Cost has held broadly flat over the period. Evidence
> supports a change in Payroll Cost; current data cannot determine whether this reflects
> capability — that would require additional driver-level evidence."

This is a general RULE, not a one-off string replacement: any of the mission's seven named
inferential terms (capability, productivity, leadership, customer loyalty, market leadership,
operational excellence, maturity) triggers the same downgrade when the archetype has no reliable
single driver — checked live only on the HR pack's own authored vocabulary (the one domain whose
`metric_noun` actually contained a gated term), but the gate applies platform-wide.

## Principle carried through every replacement above

Every phrase in this guide is either (a) a literal domain-appropriate business action a real
manager in that function would recognise, or (b) a metric-named fallback that is always
concretely true ("Launch a Targeted Improvement Initiative for {metric}") — never a template that
could read as correct in one domain and absurd in another. None of the mappings above invent a
business fact; they only choose which already-true sentence to say.
