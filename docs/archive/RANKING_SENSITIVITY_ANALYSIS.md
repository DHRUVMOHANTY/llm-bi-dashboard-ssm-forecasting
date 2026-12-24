# Ranking Sensitivity Analysis

No production code was changed for this step. All simulations are arithmetic performed on the
already-captured, real component breakdowns from `HEADLINE_SCORE_BREAKDOWN.md` — each of the 7
named `score_business_importance` weights (`ekl_priority=25, business_criticality=15,
decision_impact=15, forecast_relevance=15, risk_contribution=12, cross_domain_importance=10,
statistical_significance=8`) was perturbed one at a time by +10%, +15%, +20%, +30%, +50%, and
+100%, holding every candidate's underlying component *fraction* fixed and recomputing the total.
Full script and raw output: `analyze_headline_audit.py` / `analysis_output.json` (scratch, not
committed to the repo).

## Result 1 — weight tuning cannot fix any of the 14 domains

**For all 14 domains, no single-factor weight increase up to +100% changes which candidate wins
the top-2 comparison within the real eligible pool.** Where the current winner beats the runner-up
by a real margin (e.g. Pipeline's Maintenance Cost 34.76 vs Energy Consumption 14.14, a 2.5×
ratio), the gap is too large for any bounded weight change to close. Where the "runner-up" is
actually a wall of alphabetically-broken ties (Manufacturing, LPG, CRM), every tied candidate has
an *identical* component vector, so no weight change can differentiate between them — a weight
multiplies a shared value by a shared factor and preserves the tie exactly.

This is the sprint's central quantitative finding: **the defect is not a mistuned weight**. Nothing
inside `score_business_importance`'s existing 7-factor formula, at any weighting, changes any of
the 14 outcomes.

## Result 2 — the categorical eligibility gate is sensitivity-immune by construction

The dominant mechanism in 4/14 domains (Pipeline, Supply Chain, HR, Logistics — see
`HEADLINE_FAILURE_CLUSTERING.md`) is not a score at all: `hierarchy_preferred_headline`'s
`elif default_class in PROTECTED:` branch filters the eligible set to `{EXECUTIVE, BUSINESS}`
**before any score is computed**, so Operational candidates such as Pump Efficiency, OTIF, or
Attrition Rate are excluded from consideration entirely — not outscored, excluded. A `score_
business_importance` weight cannot flip a decision that never reached scoring. This is confirmed
directly: in every one of those 4 domains, the "runner-up" figures in `HEADLINE_SCORE_BREAKDOWN.md`
that an executive would actually pick (Pump Efficiency, OTIF, Attrition Rate, Route Efficiency) all
show `business_importance_score` values identical to their peers (2.24–2.40) — their score was
never even the deciding factor because they were never in the pool being scored.

## Result 3 — hypothetical new factors (Trend/Driver/Recommendation Strength) would not resolve the ties either

The mission's Trend Severity / Driver Strength / Recommendation Strength columns were captured
live (`HEADLINE_SCORE_BREAKDOWN.md`) even though production's ranking never reads them, precisely
to test whether *adding* them as new factors would help. It would not, for a structural reason
distinct from Result 1: **these signals are computed for only 1–4 of a domain's 10–21 candidates.**

| Domain | Candidates with ANY driver/risk/recommendation evidence | Total candidates |
|---|---|---|
| Pipeline | 1 (Maintenance Cost — the winner itself) | 12 |
| Manufacturing | 1 (Record Count — excluded by class, not even eligible) | 21 |
| LPG | 0 among the eligible Operational pool | 11 |
| Logistics | 1 (Freight Spend — the winner itself) | 19 |

In every failure-cluster domain, the metric that already has trend/driver/risk/recommendation
evidence is either the (wrong) winner itself or a candidate excluded from eligibility by Category 1
— never one of the genuinely-better excluded candidates. Adding these as new ranking factors, at
today's evidence coverage, would at best let the current winner win by an even larger margin; it
would not surface Pump Efficiency, OTIF, or Attrition Rate, because `driver_engine` / `risk_engine`
/ `recommendation_engine` never computed anything for them in the first place. A factor with no
data for 90%+ of candidates cannot discriminate among them.

## Result 4 — what WOULD change an outcome (structural, not a weight)

Since no in-formula weight change works, the only changes that are evidenced to matter are
structural:

1. **Widening the eligibility filter** (Category 1's fix) — changes the outcome in exactly the 4
   domains it targets, but (per Result 1) does not by itself pick the *right* member of the newly-
   eligible pool when that pool is heavily tied (as it already is in LPG, CRM, and would be in
   Pipeline/Logistics/Supply Chain/HR too — see the tie-cluster tables in
   `HEADLINE_SCORE_BREAKDOWN.md`). A materiality margin or additional differentiating evidence is
   needed alongside it, not instead of it.
2. **Extending forecast/risk/driver/recommendation evidence coverage** to more of the candidate
   universe (not just the currently-favoured 1-4 metrics) — this is the only lever that could make
   Result 3's factors actually informative, and it lives in a different engine
   (`intelligence_layer.figures`, `driver_engine`, `risk_engine`) than the ranking logic itself.
3. **Enabling the EKL Narrative Adapter** — would activate `ekl_priority` (25 pts) and `business_
   criticality` (15 pts), the two highest-weighted, currently-always-zero factors, and would also
   make "Business Objective" resolvable (currently `unresolved` on literally every row of the
   corpus). This is an environment/config change, not a ranking-logic change, and out of this
   sprint's scope to evaluate further.

See `MINIMUM_FIX_RECOMMENDATIONS.md` for which of these is recommended as the smallest, most
evidence-supported next step.
