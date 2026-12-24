# Shadow Ranking Report

Experimental validation only. **No production code changed. No production output changed.**
Everything in this sprint runs in a standalone package (`services/backend/shadow_ranking/`) that
no production module imports — verified by `grep -rn "shadow_ranking" services/backend
--include=*.py` returning only this package's own files, its tests, and the offline experiment
script used to generate this report's data. Nothing is persisted to `data/dashboards/`.

## Step 1 — the Shadow Ranker

`shadow_ranking/engine.py::compute_shadow_ranking(all_profiles, default_name, adapter, bundle,
evidence_coverage)` — a pure function, never called from any live request path. Inputs:

- **Current candidate list** — `ranking.profiles` (the exact `MetricProfile` objects production's
  own ranking already produced; not recomputed).
- **Current production scores** — reuses `executive_metric_intelligence.classify_metric` and
  `score_business_importance` UNCHANGED for 5 of 7 factors (`ekl_priority`, `business_criticality`,
  `decision_impact`, `cross_domain_importance`, `statistical_significance`) — these are not
  evidence-coverage-dependent and this experiment does not touch them.
- **EvidenceCoverage side-channel** — the Evidence Coverage Sprint's `ca.evidence_coverage` (up to
  25 ranked candidates now carry real forecast/driver/risk/recommendation evidence, vs. production's
  narrow 1-4).

Two deliberate departures from production, both fully documented in the module docstring:

1. `forecast_relevance` and `risk_contribution` are recomputed from `EvidenceCoverage` instead of
   the narrow `bundle.figures`/`bundle.risks` — testing the exact substitution the Evidence
   Coverage Sprint's own closing line anticipated.
2. Two NEW factors, `driver_strength` (8 pts) and `recommendation_strength` (8 pts), sourced from
   the same side channel — signals that did not exist as ranking inputs anywhere before this
   sprint.
3. The BUSINESS-default eligibility gate is WIDENED to also admit OPERATIONAL candidates — but
   gated by a **15.0-point materiality margin**, the same discipline production's own
   `_SAME_CLASS_MARGIN` already uses for same-class swaps, extended here to a new cross-class
   case. This directly tests Minimum Fix Recommendation #1 from the Headline Ranking Audit, which
   explicitly said this widening is unsafe WITHOUT richer evidence first — this sprint supplies
   that evidence, so the combination is what's under test.

Every other rule (class order, the Sprint 2 Structural/Technical floor, the Operational-default
rule) is reused unchanged. Nothing is persisted — `compute_shadow_ranking` returns a
`ShadowRankingResult` dataclass held only in memory for the duration of the experiment script.

## Step 2 — dual execution, all 14 canonical domains

For every domain: the REAL, unmodified production pipeline generated the dashboard (identical to
every prior sprint's methodology — `create_session` → `apply_message` → `persist`), then, from the
SAME captured `ranking`/`bundle`/`evidence_coverage`/`adapter`, the shadow ranker computed its own
independent pick — entirely after the fact, never fed back into the session.

| Domain | Production headline | Shadow headline | Changed? |
|---|---|---|---|
| Retail | Revenue | Revenue | No |
| Marketing | Ad Spend | Ad Spend | No |
| Pipeline | Maintenance Cost | Maintenance Cost | No |
| LPG | Dispatch Volume | Dispatch Volume | No |
| Supply Chain | Carrying Cost | Carrying Cost | No |
| CRM | Customer Lifetime Value | Customer Lifetime Value | No |
| Finance | Revenue | **Revenue Growth** | **Yes** |
| HR | Payroll Cost | Payroll Cost | No |
| Northwind | Revenue | Revenue | No |
| Chinook | Customer Count | Customer Count | No |
| Superstore | Sales | Sales | No |
| Manufacturing | Machine Availability | **Wip Inventory Turns** | **Yes** |
| Logistics | Freight Spend | **Shipment Volume** | **Yes** |
| SaaS | Mrr | Mrr | No |

**3 of 14 domains (21%) changed.** This is the sprint's first major finding: richer evidence,
even with a widened eligibility gate, is FAR more conservative than the Headline Ranking Audit's
diagnosed defect count (7 domains flagged NO/UNCERTAIN) would suggest. See
`SHADOW_REGRESSION_REPORT.md` for why.

### Two methodology bugs found and fixed during this sprint (documented for reproducibility)

1. **Wrong baseline for already-gated domains.** LPG/CRM/Manufacturing's production headline
   (`ca.metric`) is ALREADY production's own post-gate winner (Sprint 2's Structural-floor fix
   already fired for these three). Feeding that post-gate value as the shadow ranker's
   `default_name` misclassified its `MetricClass` as OPERATIONAL, which incorrectly routed it
   through the OPERATIONAL-default branch (eligible = Business/Executive only) — silently
   excluding every OTHER Operational peer from ever being compared. Fixed by reconstructing the
   TRUE raw statistical default (metric_intelligence's own tier-1-by-`importance_score` pick,
   pre-gate) as the shadow ranker's actual starting point — exactly what surfaced Manufacturing's
   real result (`Machine Availability` → `Wip Inventory Turns`).
2. **Evaluation harness spuriously "fixed" an unrelated bug.** The dashboard-clone builder used to
   evaluate a shadow headline via the real `headline_evaluator` injected the winning candidate as
   a KPI tile — even when the shadow winner was IDENTICAL to production's. Since several
   production dashboards already suffer the (separately-documented) headline-vs-KPI-tile
   disconnect, this injection silently "corrected" that unrelated defect purely as a test-harness
   side effect, producing quality deltas (e.g. CRM Weak→Good) with zero connection to ranking.
   Fixed by only reconstructing/re-evaluating a shadow dashboard when the winner actually differs
   from production; unchanged domains reuse `production_eval` byte-for-byte.

Both bugs are disclosed here because they materially changed the results (pre-fix: 2 changes,
post-fix: 3 changes, and several spurious "improvements" on unchanged domains were eliminated) —
matching this sprint's own "measured results only" discipline.

See `HEADLINE_DIFFERENCE_REPORT.md` for the exact evidence trail behind each of the 3 changes,
`SHADOW_VS_PRODUCTION.md` for the executive comparison, `SHADOW_SCORE_ANALYSIS.md` for the
aggregate metrics, `SHADOW_REGRESSION_REPORT.md` for the fix/regression analysis, and
`GO_NO_GO_DECISION.md` for the final recommendation.
