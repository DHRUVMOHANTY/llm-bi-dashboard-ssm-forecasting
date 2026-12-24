# Business Importance Score — Ruleset 3 (Phase 67A)

Implementation: `services/backend/executive_metric_intelligence/importance.py`.

## What was found before writing any code

Before designing a scoring model, the codebase was audited for signals that already exist and
could be reused rather than reinvented:

- **EKL priority** — `Concept.importance` (0-1), authored per concept since Phase 48B.
- **Business criticality** — `BusinessReasoningContext.business_impact` /
  `.executive_decision`, authored per KPI since Phase 52, surfaced by Phase 65B.
- **Decision impact** — `DecisionPackage.metric` + `.sufficient` (Phase 37) — a single pointer,
  not a list (see the ordering note below).
- **Forecast relevance** — `Figure.forecast_growth` (has a live forecast) and
  `MetricProfile.forecast_target` (forecast-eligible per metric_intelligence, Phase 22).
- **Risk contribution** — `Risk.metric` (Phase 29B.2) — risks are a list, so this is a real
  per-candidate signal, unlike decision impact.
- **Cross-domain importance** — `Concept.concept_role` (revenue/profit/margin/retention are
  domain-neutral value-driver roles) and metric_intelligence's own core-entity-count distinction
  (Phase 42 FIX 5).
- **Statistical significance** — `MetricProfile.importance_score` (Phase 22), the platform's
  existing, purely statistical ranking score — the one signal the brief explicitly says must NOT
  dominate.

All seven factors the brief asks for already had a real, existing source. This module composes
them; it does not invent a new measurement for any of them.

## The seven factors and their weights (sum to 100)

| Factor | Weight | Source | 0/0.5/1 meaning |
|---|---|---|---|
| EKL priority | 25 | `concept.importance` | authored 0-1 value directly, or 0.5 neutral prior for an authored-but-unresolved-concept KPI, or 0 when unauthored |
| Business criticality | 15 | authored `business_impact`/`executive_decision` text | 1 if either is non-empty, else 0 |
| Decision impact | 15 | `DecisionPackage.metric == name` and `.sufficient` | 1 sufficient / 0 insufficient / **not computable** pre-selection (see below) |
| Forecast relevance | 15 | `Figure.forecast_growth` / `MetricProfile.forecast_target` | 1 has a live forecast / 0.5 forecast-eligible only / 0 neither |
| Risk contribution | 12 | any `Risk.metric == name` | 1 cited / 0 not cited |
| Cross-domain importance | 10 | `concept_role` in {revenue, profit, margin, retention}, or a genuine core-entity count | 1 / 0.5 / 0 |
| Statistical significance | 8 | `MetricProfile.importance_score` normalised to 0-1 | the platform's existing statistical score — smallest weight by design |

Weights were set so that no single factor — least of all the statistical one — can carry a
candidate to a high score alone. A metric with a maxed-out `importance_score` (100) but no EKL
authoring, no risk citation, no forecast, and no decision reaches at most ~13 points once cross-
domain and statistical contributions are combined (verified by
`test_business_importance_never_uses_statistical_score_alone`), versus an authored, risk-cited,
forecasted Executive KPI which comfortably reaches 70-90+.

## Why "decision impact" is honestly 0 during headline selection

`studio_session/orchestrator.py::_build_canonical_analysis` computes the headline metric BEFORE
Decision Intelligence runs — `ca.decision_package` does not exist yet at the point a candidate's
importance would need scoring for the headline gate. `DecisionPackage` also carries a single
`metric: str` field, not a list — the package is always built FOR whichever metric already won,
so "does this decision concern this candidate" is only ever a meaningful, non-circular question
AFTER the headline is chosen. `_decision_impact()` returns `None` (not a fabricated 0 disguised as
a real answer) in that case, and the score composer reports it honestly: `"decision impact not yet
computable (scored before Decision Intelligence, or this candidate isn't the live decision's
metric)"`. The factor becomes a real signal only when this function is called post-hoc — exactly
what `qa_engine.checks.check_business_importance` does, after the full pipeline (including Decision
Intelligence) has already run for that domain.

## Every score is explained, never a bare number

Per Ruleset 7's "confidence must explain why" discipline (already established by Phase 66B for
Decision Confidence), `score_business_importance()` always returns exactly 7 reasons — one per
factor, in order — alongside the numeric breakdown. `qa_engine.checks.check_business_importance`
enforces this as a standing regression tripwire (`len(breakdown.reasons) >= 7`).

## Live example (HPCL Retail, this phase's own validation run)

Headline: Revenue, class Executive, Business Importance Score **83.75**. HPCL Supply Chain (after
the headline gate replaced "Carrying Cost" with "Otif"): Business Importance Score **53.65** — lower
than Revenue's, appropriately, since Supply Chain's live run has no active decision package
scoring `sufficient=True` and fewer risk citations for Otif specifically, but still well above any
Structural/Operational candidate in the same ranking. See `PHASE_67A_EXECUTIVE_METRIC_INTELLIGENCE_REPORT.md`
for the full live scorecard.
