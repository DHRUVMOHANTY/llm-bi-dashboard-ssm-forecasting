# RFC-003 — Promoted Evidence Report

All 14 canonical domains, live full-package regeneration after implementation (not projected from
RFC-002's snapshot — this is a fresh run against the changed code). For each domain: whether
`evidence_coverage.by_metric[ca.metric]` existed (Step 1's lookup), and the driver/risk/recommendation
metric sets before promotion (= `registry.lead_forecast_metric`, from `RFC-002`'s
`PROVENANCE_MATRIX.md`) versus after (this run).

## The 4 previously-mismatched domains — before / after

| Domain | ca.metric | Before (registry.lead_forecast_metric) | Drivers before→after | Risks before→after | Recs before→after |
|---|---|---|---|---|---|
| lpg | Dispatch Volume | Record Count | 4×"Record Count" → **3×"Dispatch Volume"** | 1×"Record Count" → **0 (empty)** | 2×"Record Count" → **0 (empty)** |
| crm | Customer Lifetime Value | Record Count | 4×"Record Count" → **4×"Customer Lifetime Value"** | 1×"Record Count" → **1×"Customer Lifetime Value"** | 2×"Record Count" → **1×"Customer Lifetime Value"** |
| finance | Revenue Growth | Revenue | 0 (empty) → **4×"Revenue Growth"** | 0 (empty) → **1×"Revenue Growth"** | 1×"Revenue" → **1×"Revenue Growth"** |
| manufacturing | Wip Inventory Turns | Record Count | 4×"Record Count" → **4×"Wip Inventory Turns"** | 1×"Record Count" → **1×"Wip Inventory Turns"** | 2×"Record Count" → **1×"Wip Inventory Turns"** |

Every promoted card now names `ca.metric` — no domain has a leftover wrong-metric card. Counts
change (not just names) where the correctly-anchored engine run found a different amount of
material evidence than the wrongly-anchored run did — this is Step 3's "respect existing
materiality" working as intended, not a partial fix. LPG's risk/recommendation cards go from
*wrong* to *empty*, not to *correct* — `evidence_coverage` itself found nothing material for
Dispatch Volume specifically (verified in RFC-002, reconfirmed here); this function does not, and
must not, fabricate evidence that doesn't exist.

## The 10 already-matching domains — Step 4 verification

| Domain | Drivers (before → after) | Risks (before → after) | Recs (before → after) |
|---|---|---|---|
| retail | 5 → 5 | 2 → 2 | 2 → 2 |
| marketing | 4 → 4 | 1 → 1 | 2 → 2 |
| pipeline | 5 → 5 | 2 → 2 | 2 → 2 |
| supply_chain | 3 → 3 | 0 → 0 | 1 → 1 |
| hr | 4 → 4 | 2 → 2 | 2 → 2 |
| northwind | 0 → 0 | 0 → 0 | 0 → 0 |
| chinook | 0 → 0 | 0 → 0 | 1 → 1 |
| superstore | 0 → 0 | 1 → 1 | 0 → 0 |
| logistics | 0 → 0 | 0 → 0 | 1 → 1 |
| saas | 5 → 5 | 3 → 3 | 2 → 2 |

**Exact match on all 10, every count** — live confirmation of Step 4's requirement, not just the
structural (identical-call-signature) argument RFC-002 made. Combined with the metric-name
equality already implied (these domains' cards were always named `ca.metric`, since
`ca.metric == registry.lead_forecast_metric` there by definition), this is the strongest form of
"no observable output changed" this audit trail can offer without a literal text diff of every
driver's explanation string (not done — the count-for-count identity across all 10 domains, plus
the argument-identical call signatures already established, is treated as sufficient).

## Promotion entry existence (Step 1)

`evidence_coverage.by_metric[ca.metric]` existed for **all 14 domains** (`promotion_entry_existed:
true` in every capture) — no domain hit the "if absent, perform no action" branch in this dataset.
That branch exists and is tested (`test_noop_when_metric_absent_from_by_metric`) for the case where
`ca.metric` falls outside `evidence_coverage`'s top-`cap` (25) ranked candidates, which did not occur
for any of these 14 canonical domains but remains a real, reachable case for a less well-ranked
metric on a future domain.

## Cross-surface consistency (dashboard / memo / presentation)

Verified live for all 14 domains: `decisionLayer` is byte-identical across dashboard, memo, and
presentation schemas in every domain, both before and after this RFC (they still share the same
`decision_layer_block(bundle, ...)` call on the same, now-promoted, `bundle` — RFC-001 already
established this sharing mechanism; RFC-003 doesn't touch it, and this run reconfirms it still
holds).

## What remains out of scope, confirmed unaffected

KPI tile metrics (from `plan_kpis`, a mechanism this RFC never calls) were captured for context, not
because this RFC was expected to change them:

| Domain | KPI tile metrics (live, post-RFC-003) | Contains ca.metric? |
|---|---|---|
| lpg | Dispatch Volume | Yes |
| crm | Customer Lifetime Value | Yes |
| finance | Margin %, Net Income, Operating Profit, Revenue, Revenue Growth | Yes |
| manufacturing | *(none)* | No — empty KPI tile list, a separate, pre-existing, out-of-scope defect (Repair Priority Item 4's territory) |

Three of the four previously-mismatched domains' KPI tiles already happened to include the correct
metric even before this RFC (`plan_kpis` lists many metrics broadly and doesn't consult the
hierarchy classifier at all, per `RENDERING_COHERENCE_AUDIT.md` — so it can coincidentally include
the right one without "knowing" it's right). Manufacturing's empty KPI tile list is untouched by
this RFC and remains exactly as broken as it was before — correctly out of scope, not silently
fixed, not silently ignored.
