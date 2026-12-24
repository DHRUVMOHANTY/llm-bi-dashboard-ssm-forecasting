# Business Causal Graph Report — Phase 69, Module 4

## What this module is (and isn't)

`executive_business_reasoning/causal_graph.py` is a thin wrapper, not a new ontology. It reuses the
EXACT authored `kpi_dependency_graph` every domain pack's `narratives.json` already carries — the
same authored relationships v2.0 activated as `business_plausibility.causality` (Ruleset 8,
`check_causal_validity`) after finding it had zero runtime consumers. This phase adds one thing
that genuinely didn't exist: the REVERSE edge set (`children`), computed once, so a KPI's
downstream dependents are queryable as cheaply as its upstream parents — needed by Module 6 (which
walks parents) and by Module 3 (which reasons over parents AND children together via
`related_concepts`).

## Example (HR, verified live)

```
payroll_cost
  parents:  [headcount, job_grade]        <- payroll_cost DEPENDS ON these
  children: []                             <- nothing depends on payroll_cost

headcount
  parents:  []                             <- headcount has no authored parents
  children: [payroll_cost]                 <- the reverse edge, computed by this module

employee_attrition_rate
  parents:  [employee_engagement_score, overtime_hours, employee_satisfaction]
  children: [cost_per_hire]
```

`headcount` and `job_grade` are inherited concepts (`core/people`, `hr`'s own dimension file
respectively) — the graph traverses the EFFECTIVE concept set (inheritance already flattened by
the pack loader), not just a domain's own authored concepts.

## How every other module consumes it

| Module | Uses |
|---|---|
| 3 (Cross-KPI Reasoning) | `related_concepts(id, graph)` = parents ∪ children — the set a target KPI is allowed to reason jointly with; a pattern never fires across two KPIs the graph doesn't link |
| 6 (Driver Attribution) | `parents_of(id)` — the target's causal parents become the Mechanism clause + evidence sources |
| 8 (Recommendation Generator) | `parents_of(id)`, filtered to the highest-importance parent — the "Business Lever" (a controllable variable, not the lagging target itself) |
| 9 (Contradiction Engine) | (indirectly, via `Concept.related`, a parallel authored field — see below) |

## A deliberate scope note: two different "relatedness" fields exist, used for different purposes

`kpi_dependency_graph` (this module) encodes DIRECTIONAL causal dependency ("payroll_cost depends
on headcount"). `Concept.related` (a separate, per-concept authored tuple in `ontology.json`, e.g.
`employee_attrition_rate.related = (employee_retention_rate, employee_engagement_score)`) encodes
UNDIRECTED topical relatedness, used by Module 9's `inverse_kpi_same_direction` check specifically
because that check needs symmetric "these two are the same underlying phenomenon" pairs
(Attrition/Retention), not directional causation. Both are real, both are authored, both are reused
as-is — this phase did not merge them into one graph, since they answer different questions and
merging would have silently changed which pairs Module 9 checks.

## Live validation

`qa_engine.run_all`: `causal_validity` (v2.0's Ruleset 8, unaffected by this phase) remains 14/14
pass. The new `executive_reasoning` check (Module 9, built on the SAME graph) found one real,
live-observed contradiction — HPCL Pipeline's Energy Consumption and Pipeline Throughput, both
authored `related` and inversely polarized, both moved "up" in the same period — see
`BUSINESS_REASONING_REPORT.md` for the full finding and an honest discussion of why this may be a
legitimate scale effect rather than a true defect.
