# Production Integration Report

## What this sprint did

Promoted Decision C from `GO_NO_GO_DECISION.md` (Shadow Ranking Validation sprint) from an
unwired, offline experiment into live production headline selection — and nothing else. Every
change is additive/optional and defaults to exactly the pre-integration code path when
`evidence_coverage` is unavailable.

## The six changes, as implemented

| # | Brief | File | What changed |
|---|---|---|---|
| 1 | EvidenceCoverage forecast | `executive_metric_intelligence/importance.py` | `score_business_importance` sources `forecast_relevance` from `evidence_coverage.by_metric[name].forecast` when a coverage entry exists; falls back to `bundle.figures` (unchanged) otherwise |
| 2 | EvidenceCoverage risk | same file | `risk_contribution` sources from `evidence_coverage.by_metric[name].risks`; falls back to `bundle.risks` otherwise |
| 3 | Driver strength | same file | New factor, 8 points, `1` if `evidence_coverage.by_metric[name].drivers` is non-empty, else `0`. Contributes `0` (not fabricated) when no coverage entry exists |
| 4 | Recommendation strength | same file | New factor, 8 points, same pattern, sourced from `.recommendations` |
| 5 | Eligibility widening | `executive_metric_intelligence/headline.py` | The BUSINESS-default branch of `hierarchy_preferred_headline` admits OPERATIONAL candidates into `eligible` — **but only when `evidence_coverage is not None`** (see "One deliberate deviation from the brief" below) |
| 6 | Materiality guard | same file | `_CROSS_CLASS_MARGIN = 15.0` (identical value to the existing `_SAME_CLASS_MARGIN`) gates the BUSINESS→OPERATIONAL swap exactly like same-class swaps already are; never lowered |

`score_business_importance` and `hierarchy_preferred_headline` both gained one new optional
parameter, `evidence_coverage=None`. `studio_session/orchestrator.py`'s three internal wrapper
functions (`_hierarchy_preferred_headline`, `_headline_from_ranking`) thread it through. The single
real call site that now supplies it is `_build_canonical_analysis`'s headline-selection line
(`orchestrator.py:377-378`), which already had `ca.evidence_coverage` populated (Evidence Coverage
Sprint, Mission 2) — production headline selection is the only pipeline path Shadow Ranking
Validation ever tested, so it is the only path wired.

## One deliberate deviation from the brief, and why

The brief's Change 5 says "expand eligibility," full stop. While implementing it, I found two other
production call sites of the same shared `hierarchy_preferred_headline` function —
`dashboard_intelligence/widget_planner.py:96` and `intelligence_layer/figures.py:231` — neither of
which passes `bundle` or would ever pass `evidence_coverage`. If the eligibility widening applied
unconditionally, those two callers would also gain access to the widened, OPERATIONAL-admitting
pool, using ONLY the bundle-independent scoring factors (max ~58 of the 116 possible points) —
a configuration Shadow Ranking never tested, and specifically the kind of change the brief's own
"Do NOT modify dashboard rendering" rule was written to prevent (`_lead_forecast_metric` feeds the
deck's outlook forecast selection).

So the widening in Change 5 is additionally gated: it only takes effect when `evidence_coverage is
not None`. Since only `orchestrator.py`'s headline-selection call site passes it, the other two
callers are provably byte-identical to pre-integration behavior — verified by reading every call
site, not assumed.

## Verification methodology (and a self-caught bug in it)

1. **39 unit tests** (5 new, 1 updated, 33 pre-existing) in
   `tests/test_executive_metric_intelligence_67a.py`, plus the pre-existing 12
   `test_evidence_coverage.py` and 9 `test_shadow_ranking.py` — all pass.
2. **Self-caught regression during implementation**: my first draft of the cross-class margin check
   in `hierarchy_preferred_headline` hoisted the `score_business_importance` calls for
   `best`/`default` to run unconditionally, before the early-return for "strictly higher class —
   always an improvement." That's eager where the original function was lazy — it ran
   `score_business_importance` (and therefore `_authored_concept`) on paths that previously never
   needed a score at all, and one pre-existing, unrelated bug in
   `business_plausibility.constraints._concept_aliases` (`'_Concept' object has no attribute
   'aliases'`) surfaced through that new call path, failing an existing test
   (`test_gate_replaces_structural_winner_with_executive_candidate`). Fixed by restoring the
   original lazy structure — scores are computed only inside the two branches that actually need
   them. Caught by running the existing test suite before trusting the change, not by inspection.
3. **Two full, real 14-domain regenerations** — not one, and not a synthetic comparison. See
   `PRODUCTION_VS_SHADOW.md` and `BENCHMARK_REPORT.md` for why a real "before" pass (not a cloned
   dashboard with an injected KPI tile) was necessary: my own first capture script made the exact
   same methodological mistake Shadow Ranking Validation's own script made and had to fix — cloning
   a dashboard and injecting a KPI tile for the "other" headline choice papers over a real,
   pre-existing rendering defect (see below) and produces a false quality delta. I caught this by
   temporarily reverting the one-line `orchestrator.py` call-site change, regenerating Manufacturing
   for real, and comparing its actual persisted KPI tiles — not by assuming my first script was
   correct.
4. **Full backend pytest suite**, run twice (before touching dashboard generation, and again after
   the diagnostic revert/restore cycle): same 4 pre-existing baseline Northwind/asyncio-event-loop
   failures every phase this project has reported, 0 new failures both times.
5. **Executive QA spot-check** (`qa_engine.runner.run_full`, unmodified, run live against 4 real
   datasets): completes without error, produces normal `business_importance_score` values. QA's own
   headline call (`qa_engine/runner.py` line ~68) never passes `evidence_coverage`, so by
   construction it is unaffected — verified structurally (the call site was read, not touched) and
   confirmed live (no crash, no behavior change in kind).

## Honest bottom line

The measured real-world result does not match the brief's stated expectation
(Headline Accuracy ≈42.9%) — it stayed at 28.6%, unchanged. This is not an implementation defect;
see `PRODUCTION_VS_SHADOW.md` for the two fully root-caused reasons. Zero regressions. Full detail
in `BENCHMARK_REPORT.md` and `REGRESSION_REPORT.md`. Recommendation and rationale in this report's
closing section is superseded by — read instead — `GO_NO_GO` framing already settled by the prior
sprint; this sprint's own conclusion is: **keep the integration live** (safe, evidence-justified,
delivers one real measured gain — Manufacturing's Objective Alignment +20 — with zero measured
regressions), while correcting forward expectations and flagging two separate, pre-existing,
out-of-scope defects for future work (see `PRODUCTION_VS_SHADOW.md`).
