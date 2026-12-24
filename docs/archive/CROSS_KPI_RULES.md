# Cross-KPI Rules Report — Phase 69, Module 3

## The 5 archetypes

`executive_business_reasoning/cross_kpi_reasoner.py` matches a target KPI and each of its
causally-related neighbors (Module 4's graph — a pattern never fires across KPIs the pack itself
didn't relate) against 5 domain-general archetypes, keyed on `concept_role`/`polarity` (the same
closed, shared vocabulary every pack already authors) — never a hardcoded metric name:

| Archetype | Condition | Example narrative produced (live, HR pack) |
|---|---|---|
| `growth_at_cost` | target improving, a `cost`-role neighbor rising | "Payroll Cost improved, but Headcount is rising alongside it — growth funded by increasing cost, not yet proven efficient." |
| `growth_with_retention_risk` | target improving, a `retention`-role neighbor deteriorating | mission's own named example — see below |
| `efficiency_gain` | target improving, neighbor also improving | "X improved together with Y — a reinforcing gain, not an isolated move." |
| `compounding_decline` | target declining, neighbor also declining | **Live-verified**: "Attrition Rate and the causally-linked Employee Engagement Score are both deteriorating together — a compounding weakness, not an isolated one." (confidence 0.8) |
| `isolated_weakness` | target declining, neighbor healthy | "X is declining even though the causally-linked Y is healthy — the weakness looks isolated to X, not systemic." |

## The mission's own worked example, reproduced

The mission's brief gives: *"Payroll ↑, Hiring ↑, Attrition ↑ = Expansion with deteriorating
workforce efficiency."* This is a 3-KPI composite of exactly 2 of the archetypes above, evaluated
pairwise against the SAME target (Payroll Cost): `growth_at_cost` (Payroll rising alongside its
authored parent Headcount rising) fires independently of `growth_with_retention_risk` (a
retention-role KPI deteriorating alongside a rising target) — the module does not attempt to
special-case a 3-way composite; each pairwise pattern is reported on its own, and a caller (Module
10's Story Builder, or a future dashboard renderer) composes them, exactly the way the mission's own
example reads as two separate observations stitched into one sentence.

## Confidence

`0.8` when BOTH the target's and the neighbor's polarity-aware "is this good or bad" signal is
known (both concepts are polarity-authored and both have an observed move this period); `0.6` when
only a partial signal is available (e.g. `growth_at_cost` fires off the neighbor's raw direction
alone, since a `cost`-role concept is sometimes authored `polarity: neutral` — HR's own
`payroll_cost` is exactly this case — so "rising cost" is read directly from the observed move, not
inferred from a polarity stance the pack doesn't take).

## Live validation

`qa_engine.run_all`'s new `executive_reasoning` check exercises this module across all 14 domains
via the full reasoning bundle; HR real-data smoke-testing (this phase, before any regression run)
confirmed `compounding_decline` fires correctly for Attrition Rate / Employee Engagement Score
moving the same (bad) direction together, and returns empty (never fabricated) when a target metric
is unauthored or has no causal-graph coverage (verified: `totally_unauthored_metric_xyz` → `[]`).

## What was not done

A free cross-product over every pair of KPIs in a domain (would fabricate relationships the pack
never authored) — patterns are strictly bounded to `causal_graph.related_concepts`. A 6th+
archetype set (e.g. "leading/lagging indicator crossing," "seasonal co-movement") — the 5 above
directly cover the mission's own named patterns; more would need their own worked examples from the
mission or the user before being added, per this project's "don't invent scope" discipline.
