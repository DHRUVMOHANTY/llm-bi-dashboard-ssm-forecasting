# Go / No-Go Decision

## The question this sprint had to answer

"If the production ranking used richer evidence today, would executive headline quality improve?"

**Yes, measurably, but only for a narrow subset of the diagnosed defects — and only when four
specific evidence signals are used together, gated by a conservative materiality margin.**

## The measured evidence

- Headline Accuracy: 28.6% → 42.9% (**+14.3 points**, `SHADOW_SCORE_ANALYSIS.md`)
- Money Bias: 64.3% → 57.1% (**-7.1 points**, improving direction)
- Objective Alignment (where computable): 51.0 → 55.0 (**+4.0 points**)
- Domains changed: 3 of 14 (21%)
- Originally-diagnosed defects fixed: 2 of 6 named domains (Manufacturing, Logistics) — 33%
- **Regressions: zero.** No domain that was correct became wrong, in either the 14-domain headline
  comparison or the full backend pytest suite (same 4 pre-existing baseline failures, 0 new — see
  below).
- **Not separable**: `HEADLINE_DIFFERENCE_REPORT.md` proved arithmetically that removing the two
  NEW factors (`driver_strength`, `recommendation_strength`) from either side of any of the 3
  real changes drops the gap below the 15.0-point margin in ALL 3 cases — no subset of
  {forecast, risk, driver, recommendation} alone produced any observed improvement. They only
  work as a bundle.
- **Structural limit found, not solved**: `SHADOW_REGRESSION_REPORT.md`'s "entrenchment" finding
  — Marketing, Pipeline, and HR did NOT improve because their incorrect incumbent headline was
  ALREADY the most-evidenced candidate before this experiment even began (it was already the
  platform's lead metric, so `driver_engine`/`risk_engine`/`recommendation_engine` already
  computed evidence for it pre-sprint). Richer coverage alone cannot out-evidence an incumbent
  that keeps getting the same coverage upgrade its challengers do.

## Decision: **C — Adopt only the selected evidence signals, as a bundle, with the tested guard rail**

**Adopt, if and when a future sprint is authorized to touch production ranking:**

1. Recompute `forecast_relevance` and `risk_contribution` from the Evidence Coverage Sprint's
   `EvidenceCoverage` side channel instead of the narrow `bundle.figures`/`bundle.risks`.
2. Add `driver_strength` and `recommendation_strength` as two new 8-point factors, sourced from
   the same side channel.
3. Widen the BUSINESS-default eligibility gate to admit OPERATIONAL candidates.
4. **Gate #3 with a 15.0-point materiality margin** (identical to production's own existing
   `_SAME_CLASS_MARGIN` discipline) — do NOT adopt the widened eligibility without this guard;
   `SHADOW_REGRESSION_REPORT.md`'s Supply Chain near-miss (a genuine 7-point evidence lead that
   correctly did NOT trigger a swap) shows the margin is doing real, necessary work, not just
   adding friction.

**Do NOT, based on this sprint's evidence alone:**

- Lower the 15.0-point margin to catch more cases (untested; risks reintroducing the exact
  arbitrary-tie-break problem the Headline Ranking Audit found before this margin existed).
- Expect this to resolve Marketing, Pipeline, HR, or Supply Chain — it demonstrably does not, and
  no evidence-signal combination tested here would, without ALSO changing which candidates the
  Evidence Coverage Sprint computes evidence for in the first place (currently top-N by raw
  statistical score, which systematically favors the already-dominant incumbent).
- Treat this as validation of a general "richer evidence fixes ranking" thesis — it fixed 2 of 14
  domains; the majority of this initiative's diagnosed defects remain open.

## Why not A (reject) or full B (adopt everything)

**Not A**: the evidence is real, positive on every measured axis, and produced zero regressions
across both a live 14-domain dual-execution test and the full backend test suite — rejecting it
outright would discard a measured, safe improvement.

**Not full B**: "adopt Shadow Ranking" undersells what was actually learned. The mechanism only
works for a specific, narrow case (a Business-class incumbent whose evidence, even after
widening, still gets legitimately out-evidenced by a specific challenger) and explicitly does NOT
address the majority of this initiative's own diagnosed defects. Presenting this as a general
fix would misrepresent 2-of-14 as a broader validation than the data supports.

## What would be needed before Marketing/Pipeline/HR could be revisited

Not evaluated or implemented this sprint (explicitly out of scope — "no production code changed,
no production outputs changed, only evidence"), but named for the future sprint this initiative
has repeatedly signposted: the Evidence Coverage Sprint's candidate selection
(`evidence_coverage.engine._candidate_metrics`, currently "top N by raw `importance_score`")
would need to ALSO guarantee coverage for a domain's lower-ranked-but-class-eligible candidates —
not just the ones already winning on the old, narrower signal — or the entrenchment pattern this
sprint found will recur regardless of which scoring factors are added on top.
