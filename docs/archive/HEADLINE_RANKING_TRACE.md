# Headline Ranking Trace — Sprint 2, Work Item 1

Scope: review ONLY the existing headline ranking algorithm (`executive_metric_intelligence/`,
`metric_intelligence/`). No weights increased. Every claim below is a live trace against the real
Manufacturing/Pipeline/Logistics/LPG/HR datasets, not a hypothesis.

## The ranking pipeline (unchanged, for reference)

1. `metric_intelligence.build_metric_ranking()` — metadata-only role/tier/score per measure
   (additivity + format + calculated-ness; never the name).
2. `executive_metric_intelligence.classifier.classify_metric()` — one of 5 classes (Executive >
   Business > Operational > Structural > Technical), from an authored Knowledge Pack concept when
   available, else metric_intelligence's own tier as a fallback.
3. `executive_metric_intelligence.headline.hierarchy_preferred_headline()` — the gate: replaces a
   Structural/Technical/lower-class default with the best higher-class candidate anywhere in the
   ranking, when one exists.

## Root cause #1 (fixed) — the Structural floor was too narrow

Live trace, Manufacturing, BEFORE this sprint's fix (adapter unavailable — this environment's own
default):

| Metric | Role | Tier | Score | Class |
|---|---|---|---|---|
| Record Count | count | 2 | 68.0 | **structural** ← won |
| Oee | per_unit | 4 | 30.0 | operational |
| Machine Availability | per_unit | 4 | 30.0 | operational |
| Machine Performance | per_unit | 4 | 30.0 | operational |
| Production Cycle Time | per_unit | 4 | 30.0 | operational |
| Unplanned Downtime | per_unit | 4 | 30.0 | operational |
| Quality Rate | ratio_raw | 4 | 28.0 | operational |

`classify_metric("Record Count", ...)` correctly resolves **structural** (Ruleset 1's own named
example — matches `_STRUCTURAL_TOKENS`). But `hierarchy_preferred_headline()`'s floor for a
Structural/Technical default only accepted `PROTECTED = {EXECUTIVE, BUSINESS}` as valid
replacements (`executive_metric_intelligence/models.py`). Every genuine manufacturing KPI on this
dashboard — OEE, Machine Availability, Machine Performance, Quality Rate — is real, correctly
computed, but unauthored (no Knowledge Pack resolves it), so `classify_metric`'s fallback branch
puts ALL of them at **Operational**, not Business. `eligible` came back empty. Record Count won by
default, not because anything preferred it — because nothing was even considered.

**Why this is an objective, not an arbitrary, fix**: Structural/Technical are defined (Ruleset 1)
as *not business metrics at all* — a row count, an ID, a QA field. Operational is already,
unconditionally, a real business-metric class, one step above Structural in the platform's own
existing `CLASS_ORDER`. Nothing about "Operational beats Structural" needed a new weight; it needed
the floor to stop stopping at Business.

**Fix** (`executive_metric_intelligence/headline.py`): when the default is Structural/Technical,
`eligible` now also includes Operational candidates, ranked by the existing `CLASS_ORDER` first
(so a Business/Executive candidate still wins if one exists), then the existing
`score_business_importance` and raw `importance_score` as tie-breaks — no new scoring function, no
new weight, same signals the gate already used for the Business-default case.

**Live result, same trace, AFTER the fix**:

| Domain | Headline BEFORE | Headline AFTER |
|---|---|---|
| Manufacturing | Record Count Has Plateaued | **Machine Availability Has Plateaued** |

Confirmed via 2 new/updated unit tests (`test_executive_metric_intelligence_67a.py`):
`test_gate_prefers_operational_over_structural_when_nothing_better_exists` (the fixed case) and
`test_gate_is_noop_when_truly_nothing_outranks_structural` (still correctly refuses to fabricate a
replacement when literally nothing outranks a structural default).

## Root cause #2 (diagnosed, deferred) — Business-default floor unaffected, by design

Live trace, Pipeline:

| Metric | Role | Tier | Score | Class |
|---|---|---|---|---|
| Maintenance Cost | currency_additive | 1 | 97.0 | **business** ← won |
| Energy Consumption | operational_volume | 2 | 83.0 | business |
| Pipeline Throughput | operational_volume | 2 | 74.0 | business |
| Record Count | count | 2 | 68.0 | structural |
| Flow Rate | ratio_raw | 4 | 28.0 | **operational** |
| Pipeline Loss | ratio_raw | 4 | 28.0 | operational |

Maintenance Cost is genuinely **Business**-classed, not Structural — Work Item 1's Structural-floor
fix correctly does not touch this branch (widening it would mean "Operational can outrank Business",
which inverts the platform's own class hierarchy, not merely extends it). The real gap: Flow Rate /
Pipeline Loss (pipeline), Route Efficiency / Cost Per Shipment (logistics), Time To Hire / Cost Per
Hire (HR) are all genuine, meaningful business ratios, but metric_intelligence's `PER_UNIT`/
`RATIO_RAW` roles are BOTH pinned to tier 4 unconditionally — a **stored** ratio column is scored
identically to a minor per-unit attribute like "Unit Price", regardless of whether it's actually a
primary KPI. This is the same "RATIO_RAW vs RATIO" gap this project's own v2.0 audit diagnosed and
explicitly left unfixed.

**Why this was NOT fixed this sprint**: raising `PER_UNIT`/`RATIO_RAW`'s tier is a change to
`metric_intelligence.ROLE_TIER_SCORE`, a table consulted by every ranking on every dataset in the
corpus, not just these 4 domains — a materially larger blast radius than a single gate branch, and
the docstring's own worked example (a stored "Discount" column must NOT become a headline) shows
the original tier-4 assignment was deliberate, not an oversight, for a real failure mode this
change could reintroduce. Per the mission's own instruction — "if a metric does not improve,
identify why, document it, and stop rather than introducing speculative changes" — this is
documented here as the confirmed, precise root cause of the residual Money Bias findings on
Pipeline/Supply Chain/HR/Logistics/Marketing/SaaS/Superstore (see `SPRINT2_BEFORE_AFTER.md` §Money
Bias), recommended as a dedicated Sprint 3 item with its own full-corpus regression validation.

## Newly discovered (out of scope, flagged) — headline vs. rendered KPI-tile disconnect

Manufacturing's fixed headline ("Machine Availability Has Plateaued") does not match any of its 4
rendered KPI tiles (Quality/Scrap/Defect/Rework Rate) — headline SELECTION and KPI TILE selection
are two independent processes (`_headline_from_ranking` vs. `dashboard_intelligence.plan_kpis`)
that don't consult each other. The SAME pattern was already visible pre-fix on CRM ("Customer
Lifetime Value Has Plateaued" with no CLV tile). Not one of this sprint's 4 confirmed defects; not
fixed; flagged for its own investigation.

## Before/after summary (14-canonical-domain fresh corpus, `SPRINT2_BEFORE_AFTER.md` has full numbers)

- Manufacturing: Record Count → Machine Availability (Structural floor fixed).
- Pipeline/Supply Chain/HR/Logistics/Marketing/SaaS/Superstore: no change — Business-default floor
  correctly untouched (diagnosed, deferred, above).
- LPG: "A Mixed Picture Across operations" → "Dispatch Volume Has Plateaued" (a side effect of a
  cleaner regeneration this sprint, not the ranking-gate change itself — LPG's default was never
  Structural).
