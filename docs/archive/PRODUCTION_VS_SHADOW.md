# Production vs. Shadow

## The question

Shadow Ranking Validation measured (offline, unwired): Headline Accuracy 28.6%→42.9%, Money Bias
64.3%→57.1%, Objective Alignment 51.0→55.0, 3/14 domains changed (Finance, Manufacturing,
Logistics). Does live production, running the exact same scoring/eligibility logic for real,
reproduce those numbers?

**No — Headline Accuracy and Money Bias did not move at all (28.6%→28.6%, 64.3%→64.3%). Objective
Alignment matched exactly (51.0→55.0). Only 2/14 domains changed (Finance, Manufacturing), not 3.**

Both real 14-domain passes behind this comparison used the actual production pipeline twice —
once with the one-line `orchestrator.py` call-site change reverted (true pre-integration), once
restored (true post-integration) — never a synthetic/cloned dashboard. See `BENCHMARK_REPORT.md`
for the full per-domain table.

## Divergence 1 — Logistics: Shadow predicted a swap; production correctly refuses it

Shadow predicted Freight Spend → Shipment Volume (Incorrect → Good, Money Bias 100→0). Live
production's `ca.metric` stays `Freight Spend`.

Traced live: both are classified BUSINESS (a same-class case, not even the new cross-class
widening). Shipment Volume's evidence-aware score (47.96) beats Freight Spend's (31.0) by 16.96
points — comfortably clearing the 15.0 `_SAME_CLASS_MARGIN`. The swap does NOT happen because
`studio_session.orchestrator._direction_conflicts` — a pre-existing guard from RC1 D-02, already
threaded through `_hierarchy_preferred_headline` before this sprint touched anything — filters
Shipment Volume out of `eligible` before scoring is even consulted:

```
Freight Spend delta sign:   -1   (declining)
Shipment Volume delta sign: +1   (rising)
direction_conflicts(Freight Spend -> Shipment Volume): True
```

Freight Spend is falling (a cost declining — good) while Shipment Volume is rising; swapping the
headline to a candidate moving the opposite direction would contradict the briefing's own
independently-composed opening sentence. This guard exists specifically to prevent that class of
cross-artifact contradiction, and it is doing exactly its job here.

**Root cause of the divergence**: `shadow_ranking/engine.py::compute_shadow_ranking` never modeled
`_direction_conflicts` at all — it has no parameter for it and never calls it. Shadow's offline
simulation was incomplete on this one axis, so it over-predicted a swap that real, guard-respecting
production correctly does not make. This is not a defect in the Production Integration; the
Production Integration inherited the guard automatically because it reuses the same
`_hierarchy_preferred_headline` wrapper the guard was already wired into.

## Divergence 2 — Manufacturing: the swap happens exactly as validated; the quality score doesn't move, because the "before" quality was never actually Good

Shadow predicted Machine Availability → Wip Inventory Turns, Weak → Excellent. Live production
makes the identical swap (confirming the ranking/scoring logic is byte-correct), but the real
measured quality is **Weak → Weak** — no change, not an improvement.

Investigated by temporarily reverting the one-line `orchestrator.py` change and regenerating
Manufacturing for real (not a clone):

```
TRUE pre-integration:  headline "Machine Availability Has Plateaued"
                        KPI tiles: Quality Rate, Scrap Rate, Defect Rate, Rework Rate
TRUE post-integration: headline "Wip Inventory Turns Has Plateaued"
                        KPI tiles: Quality Rate, Scrap Rate, Defect Rate, Rework Rate   (unchanged)
```

Neither "Machine Availability" nor "Wip Inventory Turns" was ever among this domain's 4 real
rendered KPI tiles — **before or after this sprint**. `evaluate_headline`'s F020 check fires
whenever the headline text is a generic templated phrase ("... Has Plateaued") AND no KPI tile's
name is a substring of the headline — that was already true pre-integration. This is a pre-existing
platform defect: the KPI-tile widget planner
(`dashboard_intelligence/widget_planner.py::build_context`) computes its own headline pick via its
own, separate call to `hierarchy_preferred_headline` — one that never receives `bundle` or
`evidence_coverage` (see `PRODUCTION_INTEGRATION_REPORT.md`'s "deliberate deviation" section) — and
apparently the KPI tiles it actually renders for this domain don't even track that pick either.
This sprint's change swapped WHICH incoherent metric name appears in the headline text; it did not
create the incoherence, and did not make it worse.

**Root cause of the divergence**: Shadow Ranking Validation's own evaluation harness
(`_build_shadow_dashboard`, described in `project_shadow_ranking_validation.md`) constructed an
in-memory dashboard clone and **injected a KPI tile for the winning metric when one wasn't already
present** — exactly the substitution this sprint's own first-draft capture script also made, and
had to redo without the injection once caught (see `PRODUCTION_INTEGRATION_REPORT.md`, item 3).
Shadow's "Excellent" rating for Manufacturing was earned by a KPI tile that does not exist in real,
rendered production output. This is a limitation of Shadow's own measurement methodology, not of
the ranking logic it was testing.

## What this does NOT mean

- It does not mean the ranking/scoring implementation is wrong. Every score, every class, every
  margin computation was traced by hand for both Logistics and Manufacturing and matches the
  design exactly (`SHADOW_SCORE_ANALYSIS.md`'s weights, `_CROSS_CLASS_MARGIN`/`_SAME_CLASS_MARGIN`
  = 15.0, both honored).
- It does not mean nothing improved. Manufacturing's Objective Alignment moved 20→40 — a real,
  measured, unartifacted gain (the business-objective evaluator scores headline + executive-summary
  text against expected domain concepts; "Wip Inventory Turns" apparently matches an expected
  inventory/efficiency concept better than "Machine Availability" did).
- It does not mean Shadow Ranking Validation's GO/NO-GO reasoning (Decision C, "adopt only the
  tested bundle together") was wrong about the bundle itself — every one of the 4 evidence factors
  plus the margin is still exactly what's live. What was optimistic was Shadow's own *measurement*
  of the expected quality-score payoff, for the two specific reasons above.

## Two items for future, separately-scoped work (not touched by this sprint)

1. Any future Shadow-style offline validation should model `_direction_conflicts` (or explicitly
   document that it doesn't, so predicted-swap counts aren't taken at face value).
2. `dashboard_intelligence/widget_planner.py`'s KPI-tile selection is not evidence-aware and, on at
   least Manufacturing, doesn't track ANY headline pick (old or new) into its rendered tiles. This
   is a pre-existing rendering-pipeline defect, unrelated to headline ranking, and explicitly out of
   this sprint's scope ("Do NOT modify dashboard rendering").
