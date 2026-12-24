# RFC-003 Benchmark

All figures below are measured from live, fresh full-package regeneration of all 14 canonical
domains after implementation — none are projected or carried forward from RFC-002's
`evidence_coverage` snapshot, per the mission's explicit "never projected" requirement.

## Evidence ownership (RFC-002's own methodology, recomputed live post-RFC-003)

| Artifact | Evaluable | Match (before → after) | Ownership % (before → after) |
|---|---|---|---|
| Forecast (`registry.lead_forecast_metric`) | 14 | 10 → 10 | 71.4% → **71.4% (unchanged)** |
| Driver cards | 9 → 10 | 6 → 10 | 66.7% → **100%** |
| Risk cards | 9 → 9 | 6 → 9 | 66.7% → **100%** |
| Recommendation cards | 12 → 11 | 8 → 11 | 66.7% → **100%** |
| **Overall evidence ownership** | 44 → 44 | 30 → 40 | 68.2% → **90.9%** |

Forecast ownership is **unchanged by design** — `promote_evidence` never touches
`bundle.figures.lead_forecast_metric`; that field is Phase 28's own registry value, read by
`decision_layer`'s `forecastOutlook` (already fixed at the display layer by RFC-001) and otherwise
out of this RFC's scope (the underlying candidate-pool narrowness that produces it is Repair
Priority Item 2's territory, not touched here). Driver/Risk/Recommendation ownership all reach
100% — every remaining evaluable card in every domain now names `ca.metric`.

Evaluable counts shift slightly (9→10 drivers, 12→11 recs) because promoting the correctly-anchored
evidence changed how much evidence existed for some domains, not just which metric it named — see
`PROMOTED_EVIDENCE_REPORT.md` for the count-by-count detail (e.g. Finance's drivers went from 0
evaluable to 4; LPG's recommendations went from 2 evaluable-but-wrong to 0 — correctly empty, not
evaluable, per Step 3's materiality rule).

## Decision Layer coherence (holistic — a domain is MISMATCH if any populated field disagrees with `ca.metric`)

Using one consistent, explicitly-stated rule applied identically to both the pre-RFC-003 state
(recomputed from RFC-002's live capture) and the post-RFC-003 state (this session's live capture),
across all 14 domains:

| | Before | After |
|---|---|---|
| MATCH | 10 | **14** |
| MISMATCH | 4 (lpg, crm, finance, manufacturing) | **0** |
| Coherence | 71.4% (10/14) | **100% (14/14)** |

**Documented discrepancy with RFC-002's projection, per the mission's explicit instruction not to
paper over it**: `GO_NO_GO_ITEM3.md` and `ITEM3_IMPACT_ANALYSIS.md` projected "75.0% (9/12) → 100%
(13/13)." This measurement gets 71.4% (10/14) → 100% (14/14) — the **post-RFC-003 conclusion is
identical** (full, 100% coherence, zero mismatched domains), but the **evaluable-domain denominator
differs** (14 here vs 12–13 in RFC-002's projection). The difference is a bucketing-convention
discrepancy, not a substantive one: RFC-002's projection carried forward the original Rendering
Coherence Audit's stricter per-domain "evaluable" convention (under which at least one domain with
populated driver/risk/rec content was still graded N/A rather than MATCH, for reasons internal to
that audit's own methodology this report did not have row-level access to reconstruct); this
report's rule instead grades a domain MATCH whenever every field it actually populated agrees with
`ca.metric`, which is a strictly well-defined, reproducible rule but is not guaranteed to bucket
every domain identically to the original audit's table. Both conventions agree on the outcome that
matters: zero mismatched domains remain.

## Rendering coherence — scoped honestly

RFC-003 only affects the `decisionLayer` edge of the 4-edge composite (KPI Tiles, Primary Chart,
Forecast Section widget, decisionLayer) `RENDERING_COHERENCE_AUDIT.md` established. KPI Tiles and
Primary Chart come from `plan_kpis`/chart selection, mechanisms this RFC never calls (verified: no
changed file imports or calls `dashboard_intelligence`). This report does not recompute the full
4-edge composite number — doing so accurately would require re-auditing Primary Chart selection,
which is out of RFC-003's scope and was not part of this session's live measurement. What was
measured live and can be stated with confidence: the `decisionLayer` edge itself is now 100%
coherent (14/14, above), a genuine, live-measured improvement from 71.4%; KPI Tiles were spot-checked
for context (`PROMOTED_EVIDENCE_REPORT.md`) and found unaffected, including Manufacturing's
pre-existing empty-KPI-tile defect, which remains exactly as before — correctly out of scope, not
silently fixed.

## Business Plausibility, Analytics Evaluation, QA

Detail: `RFC003_REGRESSION.md`. Summary: Business Plausibility now genuinely reachable and confirmed
healthy (80–90/100 confidence scores, no crashes) on all 4 affected domains. Analytics Evaluation's
3 core scorers (Headline Accuracy, Money Bias, Objective Alignment) unaffected by construction.
F012 (over-focus) now evaluates 1 additional domain (Finance) and fires on all 10 evaluable domains
— a nominal +1 in raw finding count, but every flag now reflects correct-metric concentration
instead of 3 of them reflecting wrong-metric concentration; not claimed as a clean win, reported as
measured. QA confirmed genuinely unreachable (a structurally separate pipeline invocation, not
merely gated-inapplicable checks — a more precise finding than RFC-001's).

## Cross-surface consistency

Dashboard, memo, and presentation `decisionLayer` blocks remain byte-identical across all 14
domains, verified live post-RFC-003 (same mechanism RFC-001 established: all three share one
`decision_layer_block(bundle, ...)` call on the same, now-promoted, bundle).

## What this benchmark does and does not claim

**Claims**: Driver/Risk/Recommendation card ownership reach 100% (from 66.7% each); overall evidence
ownership rises from 68.2% to 90.9%; holistic Decision Layer coherence reaches 100% (from 71.4%),
measured live, not projected; zero new regressions in pytest, QA, or the core Analytics Evaluation
scorers; Business Plausibility confirmed healthy on the affected domains.

**Does not claim**: that Overall Rendering Coherence (the full 4-edge composite) has been
recomputed or improved by some specific new percentage — that would require re-auditing KPI
Tiles/Primary Chart, out of scope here. Does not claim Forecast ownership improved (unchanged by
design — Item 2's territory). Does not claim F012 improved by its own raw count (it evaluates one
more domain and still fires on all of them — documented, not hidden). Does not claim Manufacturing's
empty KPI tile list is fixed (untouched, confirmed still empty).
