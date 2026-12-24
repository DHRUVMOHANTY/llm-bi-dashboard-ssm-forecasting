# RFC-002 — Item 3 Impact Analysis

`REPAIR_PRIORITY.md` (Rendering Coherence Audit) rated Item 3 — "re-anchor driver/risk/recommendation
GENERATION itself to `ca.metric`" — **High risk/complexity**, on the assumption that fixing it means
reordering the pipeline (computing `ca.metric` before `driver_engine`/`risk_engine`/
`recommendation_engine` run, so they can be called with the right metric from the start) or
recomputing evidence a second time after the fact. This RFC set out to test that assumption, not
implement anything.

## What re-ordering would actually require

`ca.metric` is computed by `studio_session/orchestrator.py::_headline_from_ranking`, which needs
`ca.evidence_coverage` as an input (Production Integration wired this). `ca.evidence_coverage` is
computed by `evidence_coverage/engine.py::build_evidence_coverage(bundle=intel.bundle, ...)`, which
needs `intel.bundle` — and `intel.bundle.drivers/risks/recommendations_v2` are exactly the fields
Item 3 wants to fix. **This is a real circular dependency**: `ca.metric` needs `evidence_coverage`,
`evidence_coverage` needs `bundle`, and `bundle`'s drivers/risks/recs are the things a reordering
would need `ca.metric` to already know. A literal "move the computation earlier" reordering is not
possible without first breaking this cycle (e.g., computing evidence_coverage from a
`bundle`-shaped object that doesn't yet have drivers/risks/recs — a real, non-trivial change touching
`assemble_intelligence`'s call order). **This part of the original High-risk rating holds up.**

## What this audit found instead: the evidence already exists

`evidence_coverage/engine.py::build_evidence_coverage` computes drivers/risks/recommendations for
**every one of up to 25 ranked candidate metrics**, not just the lead — using the exact same
`driver_engine.build_drivers` / `risk_engine.build_risks` / `recommendation_engine.build_recommendations`
functions, just called once per candidate with an explicit `metric=`/`lead_metric=` instead of
letting each engine's own `_lead_metric()` fallback resolve it. This computation already runs, on
every request, for every canonical domain — it is simply stored in `ca.evidence_coverage.by_metric`,
a side-channel the render path never reads (confirmed by grep in `RENDERING_COHERENCE_AUDIT.md` and
reconfirmed here).

Live check, all 4 currently-mismatched domains — does `evidence_coverage.by_metric[ca.metric]`
already hold usable evidence?

| Domain | ca.metric | In evidence_coverage candidates? | Has forecast | Drivers | Risks | Recs |
|---|---|---|---|---|---|---|
| lpg | Dispatch Volume | Yes | Yes | 3 | 0 | 0 |
| crm | Customer Lifetime Value | Yes | Yes | 4 | 1 | 1 |
| finance | Revenue Growth | Yes | Yes | 4 | 1 | 1 |
| manufacturing | Wip Inventory Turns | Yes | Yes | 4 | 1 | 1 |

**Yes, on all 4.** `ca.metric` is inside the top-25 ranked candidates for every mismatched domain
(unsurprising — it was chosen BY the ranking), and `evidence_coverage` already computed real,
materiality-gated driver/risk/recommendation evidence for it, plus a real forecast. LPG's risk/rec
lists are empty — the engines' own materiality gates simply found nothing to say about Dispatch
Volume specifically, which is a legitimate "no material risk/recommendation" outcome, not a gap in
this mechanism.

## Why a swap-in is provably safe for the 10 already-matching domains

`evidence_coverage`'s per-candidate calls use the identical argument list `assemble_intelligence`'s
own calls use, just with `metric`/`lead_metric` supplied explicitly instead of left to resolve via
each engine's internal `_lead_metric()` fallback:

```
intelligence_layer:      build_drivers(config, registry=registry, ranking=ranking, model=model,
                                        findings=findings)                    # metric=None → resolves
evidence_coverage:        build_drivers(config, metric=m, registry=figures, ranking=ranking,
                                        model=model, findings=findings)       # metric=m, explicit
```

When `m == registry.lead_forecast_metric` (true for all 10 already-matching domains — that's the
definition of "matching"), `_lead_metric(registry, ranking)` resolves to exactly `m`. The two calls
become argument-for-argument identical, so `evidence_coverage.by_metric[m]` and
`bundle.drivers`/`risks`/`recommendations_v2` are guaranteed byte-identical for those domains — not
empirically checked one-by-one, but structurally guaranteed by the matching call signatures. The
same holds for `risk_engine.build_risks`/`recommendation_engine.build_recommendations` (verified by
reading both call sites; same conclusion). **A swap-in — after `ca.metric` is known, replace
`bundle.drivers`/`risks`/`recommendations_v2` with `evidence_coverage.by_metric[ca.metric]`'s
equivalents when that entry exists — is a no-op on the 10 domains that already match, and a
correction on the 4 that don't.** It never has a plausible path to regress a currently-correct
domain.

## Projected effect on holistic decisionLayer coherence

Applying the swap-in logic to the captured data (not implemented, computed from the table above):

| Domain | Today (holistic) | After swap-in (projected) |
|---|---|---|
| lpg | MISMATCH (drivers/risks/recs all "Record Count") | driver cards → Dispatch Volume (MATCH); risks/recs → empty (N/A, not wrong) → **domain becomes MATCH** |
| crm | MISMATCH | drivers/risks/recs → Customer Lifetime Value → **MATCH** |
| finance | N/A (only forecastOutlook was populated, now N/A per RFC-001) | drivers/risks/recs → Revenue Growth (currently 0/0/1; would become 4/1/1) → **MATCH** |
| manufacturing | MISMATCH | drivers/risks/recs → Wip Inventory Turns → **MATCH** |

Projected holistic decisionLayer coherence: **13/13 evaluable (100%)**, up from the current 9/12
(75.0%) post-RFC-001 — all 4 remaining domains resolved, none regressed. This is a projection from
verified per-domain evidence_coverage contents, not a live-implemented-and-remeasured result; it
should be re-verified empirically if a follow-on RFC implements it.

## What this does NOT resolve

- LPG's risk/recommendation cards would go from "wrong metric" to "nothing shown" — an improvement
  (no false claim) but not "correct evidence displayed," because none exists to display. Same class
  of honest-abstention outcome RFC-001 already established for `forecastOutlook`.
- The circular-dependency problem in "What re-ordering would actually require" above is sidestepped,
  not solved — `evidence_coverage` still runs the wide sweep unconditionally (up to 25 candidates ×
  3 engines, already paid today) whether or not a swap-in consumes it. A swap-in adds a lookup and a
  field-replacement, not a new computation.
- `select_forecast_measures`'s own ≤4-item pool (feeding the ORIGINAL, narrow forecast path
  `forecasts` dict, distinct from `evidence_coverage`'s own independent 25-candidate forecast calls)
  is untouched by this analysis — Repair Priority Item 2's territory, not this one.
- The narrative_graph/Story Thesis/StoryPlan chain, and the F012 over-focus evaluator's *concentration*
  reading (as opposed to correctness), are downstream of `decisionLayer` and would inherit whatever
  the swap-in produces automatically — not separately re-verified here.

## Affected tests, dashboards, reports, QA (if a follow-on RFC implements the swap-in)

- **Tests**: `tests/test_evidence_coverage.py` (behavior of `build_evidence_coverage` itself,
  unchanged by a swap-in that only reads its output), a new test file for the swap-in logic itself
  (not yet written — out of this audit's read-only scope), `tests/test_decision_layer.py` (unaffected
  — swap-in would happen upstream, in `intelligence_layer`/`studio_session`, before
  `decision_layer_block` ever runs).
- **Dashboards**: `bundle.drivers`/`risks`/`recommendations_v2` content changes for exactly LPG, CRM,
  Finance, Manufacturing (projected above); all 10 other domains provably unchanged.
- **Reports**: `analytics_evaluation` re-scoring would be needed post-implementation — F012's
  reason-for-firing would shift (see `PIPELINE_CONSUMERS.md`) without necessarily clearing the flag;
  `check_forecast_quality`/`check_consistency` in `qa_engine` would newly become *applicable* on
  these 4 domains (see `PIPELINE_CONSUMERS.md`) — whether they then pass is untested, a genuine
  open question for a follow-on implementation to measure, not assume.
- **QA**: structurally reachable this time (unlike RFC-001, which was structurally unreachable from
  `qa_engine`) — because the swap-in changes `bundle.drivers`/`risks`/`recommendations_v2` directly,
  and `qa_engine` reads those fields. A follow-on RFC MUST re-run the full QA suite, not just assert
  it's unreachable.
