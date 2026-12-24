# Executive Summary Report — v2.0 (Tasks 7/8)

## What the audit found

Every narrative-composition engine in the pipeline (`executive_narrative.narrative_authority`,
`dashboard_intelligence.build_executive_summary`, `narrative_enrichment`,
`semantic_enrichment.narrative_ground`) builds **templated, single-metric prose** —
`"{metric} {direction} to {value}"` plus at most one authored clause about that SAME metric. None
of them contrast two dimension-members or two different metrics in one interpretive sentence — the
mission's own worked example ("Digital became the largest acquisition channel, but Dealer
customers generate materially higher Customer Lifetime Value...") describes a genre of insight
this pipeline does not currently generate anywhere.

The one partial exception: `insight_graph/summary.py::build_executive_narrative()` DOES chain
Observation → Driver → Implication → Action across signal TYPES (risk/driver/forecast/
recommendation) for one metric — real multi-clause structure — but still never contrasts two
entities or two metrics. `insight_graph/relationships.py` compares metric-to-metric (Revenue vs
Profit) via a small set of curated rules, but never dimension-member-to-dimension-member (the
"Digital vs Dealer" shape specifically).

## Why this was not rebuilt this phase

Generating a genuinely new class of insight — comparing two dimension-members' behavior across
two DIFFERENT metrics (Digital's acquisition volume vs Dealer's CLV) — is new analytics, not a
wording fix: it requires a new comparison mechanism (which pairs of entities/metrics are
comparison-worthy, on what evidentiary basis) that does not exist in any of the declared-stable
reasoning engines (`entity_intelligence`, `driver_engine`, `insight_graph`). The mission's own
constraint — "No new LLM reasoning. No new architecture." — and its earlier instruction that
these engines are stable and not to be redesigned means building this properly (rather than
templating a plausible-sounding but ungrounded sentence) is out of this phase's honest scope.

## What WAS done this phase to move summaries toward business outcomes, not statistics

- **Task 1's evidence validator** (`executive_narrative/evidence_language.py`, from the prior
  phase, re-verified live this phase) already prevents the single worst instance of "describing
  statistics instead of business outcomes" found live: HR's headline asserting "Workforce Health
  And Capability Has Plateaued" with no supporting evidence. Re-confirmed clean in this phase's
  qa_engine run (`business_language` check: 14/14 pass).
- **The KPI ranking unification** (this phase, Tasks 1/2) means the metric a summary is built
  ABOUT is now more often the domain's genuinely important one (Employee Attrition Rate, not
  Payroll Cost, for HR; Customer Acquisition Cost, not Ad Spend, for HPCL Marketing) — a summary
  describing the RIGHT metric's statistics is a real improvement even before touching the
  sentence-composition layer itself, since the mission's own complaint ("statistics instead of
  business outcomes") is partly a symptom of describing the wrong statistic in the first place.
- **Percentage labeling** (Task 10, this phase) makes existing summary sentences state what a
  percentage actually measures (contribution share vs YoY vs growth) rather than leaving it
  ambiguous — a direct, bounded step toward "business insight, not descriptive reporting" within
  the existing sentence-composition mechanism.

## Recommended follow-up (not done this phase — new analytics, not a wording change)

A genuine "compare the two most consequential entities across two related metrics" engine would
need: (1) a rule for which metric PAIRS are comparison-worthy (reusing this phase's new
`kpi_dependency_graph` activation is a natural starting signal); (2) a rule for which
dimension-members are comparison-worthy (largest mover vs largest base, both already computed by
`entity_intelligence`); (3) a template that states the tension plainly, in the mission's own
example shape. This is a bounded, three-piece addition that reuses signals already computed by the
stable engines — recommended as the specific, scoped next increment, not attempted here without
dedicated design and regression coverage.
