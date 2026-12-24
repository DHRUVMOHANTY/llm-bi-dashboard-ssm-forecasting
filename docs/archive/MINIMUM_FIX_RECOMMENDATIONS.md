# Minimum Fix Recommendations

Per the mission brief: recommendations only, evidence-supported, nothing implemented this sprint.
No new ranking engine, scoring system, architecture, AI/LLM, heuristic hack, or hardcoded
domain rule is proposed — every recommendation reuses a pattern the codebase already has proven
safe (Sprint 2's own precedent) or targets the exact mechanism the audit traced.

## Recommendation 1 (primary) — widen the BUSINESS-default eligibility branch, WITH a materiality guard

**Where**: `services/backend/executive_metric_intelligence/headline.py`,
`hierarchy_preferred_headline()`'s `elif default_class in PROTECTED:` branch (currently `eligible
= {EXECUTIVE, BUSINESS}` only).

**What the evidence supports**: this is the single highest-leverage change — Category 1
(`HEADLINE_FAILURE_CLUSTERING.md`) accounts for 4/7 of this audit's confirmed defects (Pipeline,
Supply Chain, HR, Logistics), and `RANKING_SENSITIVITY_ANALYSIS.md` Result 2 confirms no weight
change can substitute for it, because the affected candidates are excluded before scoring, not
outscored. The pattern is not new: Sprint 2 already applied the identical widening to the
`NON_PROMOTABLE` (Structural/Technical-default) branch, and it has run clean in production since.

**Why NOT to do this alone**: `RANKING_SENSITIVITY_ANALYSIS.md` Result 1 and
`HEADLINE_FAILURE_CLUSTERING.md`'s tie-cluster tables show that simply adding Operational to the
eligible set reproduces Manufacturing's problem in every domain this would newly affect — Pipeline
alone would surface a 4-way tie (Inspection Compliance / Pipeline Downtime / Pressure / Pump
Efficiency, all `business_importance_score = 2.40`) and pick among them **alphabetically**
("Inspection Compliance" over "Pump Efficiency" — objectively the wrong one). Widening eligibility
without also addressing tie-density would trade one wrong-but-consistent defect for one
wrong-but-arbitrary defect that changes silently depending on incidental trend-data availability.

**Recommended shape** (design-level, not code): apply the SAME `_SAME_CLASS_MARGIN`-style
materiality check Sprint 2 already uses for BUSINESS-vs-BUSINESS same-class swaps to a new
BUSINESS-vs-OPERATIONAL cross-class comparison — i.e., an Operational candidate should only unseat
a BUSINESS default when its `business_importance_score` clears a real margin, not merely when it
exists. Given today's tie-heavy Operational scores (Result 3, `RANKING_SENSITIVITY_ANALYSIS.md`),
this margin would rarely be clearable without Recommendation 2 also landing — which is itself an
honest, correctly-conservative outcome: better to leave Maintenance Cost as the (known-wrong but
at least *stable*) headline than to introduce a new, less-visible defect that changes based on
which metric happened to get a forecast this run.

## Recommendation 2 (prerequisite for Recommendation 1 to be reliable, not just possible) — extend evidence coverage, not the ranking formula

**Where**: `intelligence_layer.figures` / `driver_engine` / `risk_engine` /
`recommendation_engine` — NOT the ranking code itself.

**What the evidence supports**: `RANKING_SENSITIVITY_ANALYSIS.md` Result 3 shows the Operational
tier's ties exist because `statistical_significance` is the only ever-nonzero Business Importance
component for ~90% of candidates — `forecast_relevance`, `risk_contribution`, `cross_domain_
importance` are computed for at most 1-4 candidates per domain today. This is a coverage problem
in the evidence-producing engines, not a weighting problem in the score formula (which already
faithfully reflects whatever evidence exists). No amount of eligibility-gate or weight change can
manufacture discriminating evidence that was never computed. This is explicitly a **larger, separate
piece of work** (touches 3-4 modules outside headline selection) and is named here only because
Recommendation 1 depends on it to be safe, not merely possible — it is not proposed for this
sprint.

## Recommendation 3 (narrowest, lowest-risk, smallest blast radius) — do not fix the ranking; fix the evidence-availability asymmetry in `forecast_relevance` alone

**Where**: `executive_metric_intelligence/importance.py::score_business_importance`'s
`forecast_relevance` component.

**What the evidence supports**: this is the ONLY recommendation that fixes a confirmed defect
(Marketing, Chinook — Category 2 in `HEADLINE_FAILURE_CLUSTERING.md`) without touching the
eligibility gate or needing new evidence coverage. The current logic (`importance.py`
`_has_forecast`) gives full credit for "has a live forecast," half credit for "forecast-eligible,
not yet forecasted." Marketing's Ad Spend (a raw cost input) and Return On Ad Spend (a ratio KPI)
are BOTH forecast-eligible by construction (`profile.forecast_target`), but only one was actually
forecasted by `intelligence_layer.figures` this run — an artifact of which metrics that engine
happened to prioritize, not a judgment about which is more important. **This is speculative to
prescribe further without a corpus-wide check of whether "forecast-eligible but not yet forecasted"
candidates are ever the objectively-better choice on domains outside this 14-domain sample** — per
the mission's own rule ("if a metric does not improve, identify why, document it, and stop rather
than introducing speculative changes"), this is flagged as the narrowest evidenced next step but
NOT prescribed as ready-to-implement; it would need the same before/after corpus-wide validation
discipline Sprint 2 used.

## What this sprint explicitly does NOT recommend

- **Enabling the EKL Narrative Adapter** as a "fix" — it is an environment/config change with
  platform-wide effects far outside headline ranking (it also gates Business Objective resolution,
  entity root-cause enrichment, and multiple other already-shipped features), not evaluated here,
  and not a ranking-logic change at all.
- **Raising `PER_UNIT`/`RATIO_RAW` tier scores in `metric_intelligence.ROLE_TIER_SCORE`** —
  already diagnosed and deliberately deferred by both this audit and Sprint 2, for the same
  corpus-wide-blast-radius reason.
- **Any new tie-breaking heuristic** (e.g., preferring candidates whose name matches an
  "efficiency"/"utilization" keyword) — this is exactly the "no heuristic hacks, no hardcoded
  domain-specific rules" the mission brief forbids, and the audit found no evidence it would
  generalize safely beyond the specific domains observed here.

## Summary — the smallest single change with the clearest evidence trail

If forced to pick exactly one: **Recommendation 3** (narrow the `forecast_relevance` availability
asymmetry) is the smallest, most contained, single-file, single-function change with a direct,
already-confirmed defect behind it (Marketing + Chinook). **Recommendation 1** (widen BUSINESS-
default eligibility with a materiality guard) has the larger evidenced impact (4/7 defects) but is
correctly NOT recommended standalone — it requires Recommendation 2's evidence-coverage work to be
reliable rather than merely different-but-still-wrong. This mirrors Sprint 2's own governing
principle: ship the fix whose blast radius and validation are both fully understood; document and
defer the rest.
