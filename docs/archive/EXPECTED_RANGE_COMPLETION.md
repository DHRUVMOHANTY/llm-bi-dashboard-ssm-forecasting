# Expected Range Completion — v1.1 (Task 4)

Backfilled `expected_range` (plus `expected_units`, `impossible_values`, `missing_value_rule`,
`anomaly_rule`) for the 6 packs Phase 66B's own audit found at 0% coverage — closing the exact
gap `DOMAIN_CONSTRAINTS.md` tracked as "v1.1 follow-up."

## Coverage before / after

| Pack | KPIs backfilled | Coverage before | Coverage after |
|---|---|---|---|
| hpcl_lpg | 21 | 0% | 100% |
| hpcl_pipeline | 14 | 0% | 100% |
| hpcl_refinery | 23 | 0% | 100% |
| hpcl_retail | 12 | 0% | 100% |
| hpcl_terminal | 10 | 0% | 100% |
| retail (generic) | 6 | 0% | 100% |
| **Total** | **86** | | |

All 19 organization packs now have 100% `expected_range` coverage (12 already did per Phase 66B;
these 6 close the remainder).

## Method — derived from already-authored fields, never guessed

Built `services/backend/knowledge_audit/backfill_expected_range.py`. For each KPI missing
`expected_range`, the bound is derived from that KPI's own already-authored `format` field — the
same signal `business_plausibility.constraints.resolve_range` already reads at runtime, so the
backfilled values slot directly into Ruleset 1/6's existing validation path with no new logic:

| `format` | `expected_range` | `impossible_values` |
|---|---|---|
| `percent` | `0 .. 100` | `< 0 or > 100` |
| `currency` | `>= 0` | `negative` |
| `number` (count/volume/duration/consumption/loss/index) | `>= 0` | `negative` |

**One deliberate exception, not a blanket rule**: `flash_point` (hpcl_refinery) is a physical
property that can genuinely be negative for some fuel grades. Rather than assert an unverified
numeric floor, it was marked `"any"` — the parser's own documented "no bound fabricated" behavior
for a concept with no safely inferable constraint (`parse_expected_range` already treats `"any"`
as "no check," exactly the same handling as the 12 originally-covered packs' own `"any"` entries).
This was a direct-inspection decision, not an automated one: all 86 backfilled KPIs' `format`/
`direction`/`name` fields were read before writing the derivation rule, and `flash_point` was the
one entry the blanket format-based rule would have gotten wrong.

## Verification

Idempotent by construction (skips any KPI that already has `expected_range`) — re-run confirmed
zero double-writes. All 6 packs' `kpis.json` files re-validated as parseable JSON after the
backfill. Live effect confirmed via `qa_engine`'s `domain_constraints` check (Phase 66B's own
Ruleset 6 QA check): went from `n/a` (no authored-range coverage to exercise) to **`pass`, with
real item counts**, on HPCL Retail (3 items), HPCL Pipeline (3 items), and HPCL LPG (2 items) —
the three of these six packs whose sample datasets currently display a figure among the newly-
backfilled KPIs. hpcl_refinery/hpcl_terminal have no sample dataset in the current 14-domain
roster to exercise them live yet (tracked in `DOMAIN_DATASET_REPORT.md`), but their JSON is
backfilled and will activate automatically the moment a sample dataset exists.

## What was NOT done

No KPI's `expected_range` was tightened or loosened on the 12 packs Phase 66B already found at
100% coverage — this task only fills genuine absence, never second-guesses prior authoring.
