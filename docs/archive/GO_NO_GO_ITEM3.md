# RFC-002 — GO / NO-GO on Repair Priority Item 3

## The question, precisely

`REPAIR_PRIORITY.md` framed Item 3 as one thing: "re-anchor driver/risk/recommendation generation
itself to `ca.metric`," rated High risk because the obvious implementation reorders the pipeline.
This audit's Step 7 asks a sharper question: **is that reordering actually necessary, or can
coherence exceed 95% some other way?**

## Answer: NO-GO on Item 3 as originally scoped. GO on a materially lower-risk alternative.

**Do not pursue "reorder the pipeline so `ca.metric` exists before driver/risk/recommendation
generation runs."** `ITEM3_IMPACT_ANALYSIS.md` traced the actual dependency chain: `ca.metric`
requires `evidence_coverage`, which requires `bundle`, whose drivers/risks/recs are the very thing
a reordering would move. Breaking that cycle means restructuring `assemble_intelligence`'s call
order and `evidence_coverage`'s own inputs — genuinely High risk, exactly as originally rated, and
this audit found no evidence that estimate was wrong.

**Do pursue the swap-in this audit discovered.** `evidence_coverage.by_metric` already computes
driver/risk/recommendation evidence for up to 25 ranked candidates per request — using the identical
engine functions, with an explicit metric argument instead of the implicit `_lead_metric()` fallback
— and empirically, on all 4 currently-mismatched domains (LPG, CRM, Finance, Manufacturing),
`evidence_coverage.by_metric[ca.metric]` already holds real, materiality-gated evidence, including a
real forecast. A follow-on RFC that, after `ca.metric` is computed, replaces
`bundle.drivers`/`risks`/`recommendations_v2` with `evidence_coverage.by_metric[ca.metric]`'s
equivalents (falling back to the existing values when that entry is absent or empty, so nothing is
ever downgraded) would:

- Require no pipeline reordering — `evidence_coverage` already runs, on every request, after
  `bundle` exists but before `ca.metric` is finalized; the swap-in is a lookup-and-replace after
  `ca.metric` is known, not a new computation.
- Be provably a no-op on the 10 domains that already match (identical call signatures — see
  `ITEM3_IMPACT_ANALYSIS.md`'s argument-by-argument comparison), so it carries no regression risk
  for domains not in scope.
- Projected (from live-captured `evidence_coverage` contents, not yet implemented or remeasured) to
  bring holistic decisionLayer coherence from 75.0% (9/12, current post-RFC-001 state) to **100%
  (13/13)** — comfortably clearing the 95% bar Step 7 asked about, and via a mechanism that already
  exists rather than one that needs to be built.

## Why this is GO, not just "interesting"

The core justification for treating this as materially lower risk than the original Item 3, not
merely a variant of it:

1. **The computation already happens.** `evidence_coverage` is not new work to write — it runs on
   every request today, unconditionally, and its output is simply discarded by every consumer. The
   swap-in is consumption, not generation.
2. **The safety argument doesn't rely on trusting the new code path** — it relies on the two call
   sites already being argument-identical when `m == registry.lead_forecast_metric`, which is a
   structural fact about the existing code, verified by reading both call sites side by side, not an
   assumption about untested behavior.
3. **It composes with what's already shipped.** RFC-001's `forecastOutlook` fix and this swap-in are
   independent, additive repairs to the same `bundle` object — implementing one does not require
   touching or re-validating the other.

## What is explicitly NOT claimed

- This has not been implemented. All percentages above are projections from live-captured data
  (`evidence_coverage.by_metric` contents actually read from the running system), not a
  remeasured live benchmark — a follow-on RFC implementing the swap-in must re-run the full
  14-domain capture, QA suite, and analytics evaluation suite before claiming the number, exactly as
  every prior RFC in this project has done.
- QA becomes structurally *reachable* by this change (unlike RFC-001) — `check_forecast_quality` and
  `check_consistency` would newly become applicable on the 4 previously-mismatched domains. Whether
  they pass once applicable is untested here and must not be assumed either way.
- F012 (over-focus on a single KPI) would very likely still fire on these domains post-swap-in — it
  measures concentration, not correctness, and a domain where evidence is entirely and correctly
  about ONE metric concentrates on that metric just as much as before. A follow-on implementation
  should not claim this evaluator's flags as evidence of success.
- LPG's risk and recommendation cards would go empty, not correct — the underlying data has no
  material risk/recommendation for Dispatch Volume by the engines' own materiality gates. This is
  the same honest-abstention outcome RFC-001 established for `forecastOutlook`, not a new class of
  fix.

## Recommendation

Open a narrowly-scoped follow-on RFC (suggest: RFC-003) to implement exactly this swap-in — one
function, called once per request after `ca.metric` is finalized, reading `ca.evidence_coverage` and
conditionally replacing three fields on `bundle`. Explicitly out of scope for that RFC: reordering
`assemble_intelligence`, changing `evidence_coverage`'s own computation, touching `decision_layer`,
`select_forecast_measures`, or `widget_planner` (Items 1, 2, and 4 remain separate, already-scoped
efforts). Require, as RFC-001 did: a full 14-domain regeneration, the full QA/Business
Plausibility/Analytics Evaluation suite (this time genuinely reachable, not structurally exempt),
and the full backend pytest suite, before any benchmark number is published as fact rather than
projection.
