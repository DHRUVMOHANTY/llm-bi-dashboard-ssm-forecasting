# Headline Ranking Audit

Evidence-gathering sprint. No production code was changed. Every number below comes from calling
the platform's real, unmodified ranking code (`metric_intelligence.build_metric_ranking`,
`executive_metric_intelligence.classify_metric`, `executive_metric_intelligence.
score_business_importance`, and the exact orchestrator wrapper `studio_session.orchestrator.
_hierarchy_preferred_headline`) against a freshly regenerated dashboard for all 14 canonical
domains, captured live via `headline_audit_capture.py`. The captured winner matches the real
`ca.metric` (the dashboard's actual persisted headline) on **14/14 domains** — this audit's data
is not a simulation, it is the platform's real decision, instrumented.

## What actually determines a headline (read from the code, not assumed)

The mission brief's 9-column model (Business Objective / Business Importance / Metric Tier /
Trend Severity / Forecast Severity / Risk Severity / Driver Strength / Recommendation Strength /
Confidence / **one blended Final Score**) does not exist as a single computation anywhere in the
platform. What exists instead:

1. **Statistical default pick** (`metric_intelligence.build_metric_ranking`) — every measure gets
   a `role` (metadata-only: additivity/format/derivation, never the name) → `(tier, importance_score)`
   from a fixed `ROLE_TIER_SCORE` table, then a handful of keyword nudges (executive-vocabulary
   boost, vanity-count demotion, catalog/dimension demotion). The tier-1 pool, sorted by
   `-importance_score`, gives the "default" — this is a **pure statistical/structural** score; no
   business objective, forecast, risk, driver, or recommendation evidence enters it at all.
2. **Hierarchy eligibility gate** (`executive_metric_intelligence/headline.py::
   hierarchy_preferred_headline`, wrapped by `studio_session/orchestrator.py::
   _hierarchy_preferred_headline`) — a **categorical class filter**, applied only relative to
   whatever the default's `MetricClass` already is:
   - default = EXECUTIVE → nothing is eligible, gate is a no-op.
   - default = BUSINESS → eligible = {EXECUTIVE, BUSINESS} **only**. Operational candidates are
     excluded outright, never scored, never compared.
   - default = STRUCTURAL/TECHNICAL → eligible = {EXECUTIVE, BUSINESS, OPERATIONAL} (the Sprint 2
     fix).
   - default = OPERATIONAL → eligible = {EXECUTIVE, BUSINESS}.
   Only *inside* whatever eligible set survives this filter does any score get consulted: first
   `MetricClass` order, then the 7-factor **Business Importance Score**
   (`score_business_importance` — EKL priority 25, business criticality 15, decision impact 15,
   forecast relevance 15, risk contribution 12, cross-domain 10, statistical significance 8), then
   the raw statistical `importance_score`, then alphabetical name.
3. A **direction-conflict guard** silently removes any eligible candidate whose trend direction
   opposes the default's — found live to change the winner in tie-heavy pools (see Manufacturing,
   below), a role this guard was not designed for but materially plays.

**Trend Severity, Driver Strength, and Recommendation Strength are not ranking inputs anywhere in
this chain.** They are computed by other engines (`intelligence_layer.figures`, `driver_engine`,
`risk_engine`, `recommendation_engine`) for narrative/decision purposes, but headline selection
never reads them. This audit captured them anyway (see `HEADLINE_SCORE_BREAKDOWN.md`) to test
whether they *could* discriminate the ties this ranking produces (see Step 5/6/7) — they mostly
cannot, for reasons documented below.

**Two of the 7 Business Importance factors (EKL priority, business criticality = 40 of 100
points) are structurally zero for every candidate on every domain in this environment's default
configuration**, because they require the EKL Narrative Adapter, and `EKL_NARRATIVE_ADAPTER` is
unset (off) in this deployment. A third (decision impact, 15 points) is *always* zero at real
selection time by design — Decision Intelligence runs after headline selection. That leaves only
forecast relevance (15), risk contribution (12), cross-domain (10), and statistical significance
(8) — 45 of 100 points — ever live, and even those are populated only for the small subset of
metrics `intelligence_layer.figures` happened to build a board figure for (typically 1–4 of a
domain's 10–21 candidates; see `HEADLINE_SCORE_BREAKDOWN.md`'s Trend/Forecast/Risk columns).

## Step 1 — Full ranking trace

The complete per-candidate table (all 9 requested columns, using real captured evidence where it
exists and `-` where the platform genuinely computed none) for all 14 canonical domains is in
`HEADLINE_SCORE_BREAKDOWN.md`. "Business Objective" reads `unresolved` for every single row across
every domain — confirmed structural, not a bug in this audit: `executive_business_reasoning.
objective_engine.executive_objectives()` requires a resolved Knowledge Pack via the same disabled
adapter, so objective-alignment evidence is unavailable platform-wide right now regardless of any
ranking-logic fix.

## Step 2 — Top-5 analysis, mechanical defeat reasons

Full per-domain Top-5 tables and rank-by-rank "why did N beat N+1" (only real score fields
compared, no qualitative language) are in `HEADLINE_SCORE_BREAKDOWN.md`'s companion data; the
representative pattern below appears in all 14:

> **Pipeline** — final headline: **Maintenance Cost**
> | Rank | Metric | Class | Tier | Stat | Biz |
> |---|---|---|---|---|---|
> | 1 | Maintenance Cost | business | 1 | 97.0 | 34.76 |
> | 2 | Energy Consumption | business | 2 | 83.0 | 14.14 |
> | 3 | Pipeline Throughput | business | 2 | 74.0 | 13.42 |
> | 4 | Inspection Compliance | operational | 4 | 30.0 | 2.40 |
> | 5 | Pipeline Downtime | operational | 4 | 30.0 | 2.40 |
>
> - Maintenance Cost beat Energy Consumption: `business_importance_score` 34.76 > 14.14 (Δ=20.62)
> - Energy Consumption beat Pipeline Throughput: `business_importance_score` 14.14 > 13.42 (Δ=0.72)
> - Pipeline Throughput beat Inspection Compliance: `metric_class_order` 1 (business) < 2
>   (operational) — **class decided it outright, no score was ever compared**
> - Inspection Compliance beat Pipeline Downtime: both scores tied at 2.40 exactly — **fell through
>   to alphabetical name order**
>
> **Real eligibility gate**: default is BUSINESS → eligible = {Energy Consumption, Pipeline
> Throughput} only. Pump Efficiency, Flow Rate, Leak Rate, Pipeline Utilization — the pipeline's
> actual operational-performance KPIs — are **never in the eligible set at all**, regardless of any
> score. This is the single fact that decides the outcome; nothing past this filter matters for
> "should Pump Efficiency have won" — it structurally could not.

Methodology note for ranks 3–5 in every domain's table: the code path that decides **rank 1** was
independently verified against the real production function (`_hierarchy_preferred_headline`,
including its direction-conflict guard) for all 14 domains — 14/14 match `ca.metric` exactly. Ranks
2–5 are a reconstruction using the exact comparator tuple the gate applies to its eligible set
(`class order, -business_importance_score, -importance_score, name`), generalized to the full
candidate list for exposition; production itself never computes a full ranked list past its single
winner, so ranks 2–5 illustrate the *same mechanism*, not an independently-verified production
output. One domain (Manufacturing) shows this divergence directly: the naive reconstruction's
rank-1 is "Changeover Time" (first alphabetically among ~10 tied candidates), but the verified real
production winner is "Machine Availability" — the direction-conflict guard (not captured in the
naive reconstruction) removes some tied candidates before the alphabetical fallback runs, and which
metrics survive that filter is what actually decided the winner. See `HEADLINE_ROOT_CAUSE_REPORT.md`.

## Step 3 — Executive review

Per-domain judgment: would an experienced executive select this KPI as the headline?

| Domain | Final Headline | Verdict | If NO — what should have won | Why it didn't |
|---|---|---|---|---|
| Retail | Revenue | **YES** | — | Correctly the top KPI; no defect |
| Marketing | Ad Spend | **NO** | Return On Ad Spend | Ad Spend has a live forecast (`forecast_growth=-40%`), ROAS has none computed (`None`) — `forecast_relevance` awards 15 vs 7.5 purely because a forecast happened to exist for the cost input, not because Ad Spend is more decision-relevant |
| Pipeline | Maintenance Cost | **NO** | Pump Efficiency or Pipeline Utilization (tied — see below, can't distinguish which) | Every genuine operational-performance KPI is categorically excluded from the eligible set (default class = Business) |
| LPG | Dispatch Volume | **YES** (fragile) | — | Reasonable pick, but won only because it was the one candidate with `forecast_relevance` evidence, not because it was identified as most important |
| Supply Chain | Carrying Cost | **NO** | OTIF or Order Fill Rate | Same categorical exclusion as Pipeline |
| CRM | Customer Lifetime Value | **YES** | — | Only Business-class candidate present; correct by construction |
| Finance | Revenue | **YES** | — | Reasonable; Net Income/Operating Profit are defensible alternates but not a defect |
| HR | Payroll Cost | **NO** | Attrition Rate or Time To Hire | Eligible set is **empty** — no Business/Executive rival exists at all, so Payroll Cost wins with zero contest, the most severe instance of the categorical-exclusion defect |
| Northwind | Revenue | **YES** | — | Already Executive-classed; gate is a correct no-op |
| Chinook | Customer Count | **NO** | Total (the closest proxy to a revenue figure this toy dataset has) | Customer Count gets a `cross_domain_importance` core-entity-count boost (5.0) plus a higher `forecast_relevance` (15 vs 7.5) than Total, purely because a forecast was computed for it |
| Superstore | Sales | **YES** | — | Correct; standard retail headline |
| Manufacturing | Machine Availability | **UNCERTAIN** | (reasonable-looking, but arbitrary among ~10 statistically-identical candidates) | Won via the direction-conflict guard incidentally arbitrating a 10-way tie — swap which metrics have trend data and a different one wins just as "correctly" |
| Logistics | Freight Spend | **NO** | Route Efficiency or Carrier Performance Score | Same categorical exclusion as Pipeline/Supply Chain |
| SaaS | Mrr | **YES** | — | Unambiguously correct — MRR is the standard SaaS north-star metric |

**7 YES, 6 NO, 1 UNCERTAIN** (50% by this manual review). This is higher than Sprint 2's automated
Headline Accuracy figure (28.6%) because the automated evaluator additionally checks whether the
headline resolves against a rendered KPI tile (a separate, already-documented defect from Sprint 2)
— the two numbers measure different things and are not in tension.

See `HEADLINE_FAILURE_CLUSTERING.md` for root-cause grouping of the 6 NO + 1 UNCERTAIN cases, and
`HEADLINE_ROOT_CAUSE_REPORT.md` / `MINIMUM_FIX_RECOMMENDATIONS.md` for the mechanism and the
smallest supported fix.
