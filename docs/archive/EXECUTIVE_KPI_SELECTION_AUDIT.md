# Executive KPI Selection Audit — v2.0 (Tasks 1/2)

## The pipeline, traced

```
Raw metrics (SemanticModel measures)
        ↓
metric_intelligence.build_metric_ranking()   — additivity/format/aggregation → role → static
                                                (tier, score) from ROLE_TIER_SCORE, plus
                                                name-token nudges (FIX1/2/3/5)
        ↓
executive_metric_intelligence.classify_metric()   — 5-class hierarchy:
   branch 1: Technical name-pattern
   branch 2: Structural name-pattern / vanity-count profile
   branch 3: authored EKL concept resolves → importance/role-based class (real business signal)
   branch 4: NO EKL concept resolves → metric_intelligence tier alone: tier1→EXECUTIVE,
             tier2→BUSINESS, else OPERATIONAL   ← THE GAP
   branch 5: no profile either → OPERATIONAL
        ↓
hierarchy_preferred_headline()   — gate: if the ranking's statistically-chosen `default` is
                                    NOT already Executive/Business, search the WHOLE ranking for
                                    a Business/Executive replacement. If `default` IS already
                                    Executive/Business (even wrongly, via branch 4), the gate
                                    does nothing — it never re-ranks among protected classes.
        ↓
Final headline (`ca.metric`, `ctx.headline`, `_lead_forecast_metric()` — three separate call
sites, only one of which reliably reaches this gate with a real adapter)
```

## Why Record Count, Payroll, or Cost can still become headline

Two distinct gaps, confirmed by direct code trace (not assumed):

**Gap 1 — the gate only floors, it doesn't rank.** `hierarchy_preferred_headline()` fires only
when the statistically-chosen default is Structural/Technical/Operational. It was never designed
to ask "does a BETTER (higher-class) candidate exist even though the default is already
Executive/Business?" — so once branch 4's tier fallback mislabels an unauthored currency metric
EXECUTIVE, the gate is satisfied and stops looking, even if a genuinely more important metric
(e.g. an authored, high-importance Attrition Rate) sits elsewhere in the same ranking.

**Gap 2 — branch 4 has no discriminator between "genuinely strategic" and "just additive
currency."** `metric_intelligence`'s `ROLE_TIER_SCORE` gives `CURRENCY_ADDITIVE` tier 1 by
construction (additivity + format hint alone — no business signal). Branch 4 promotes ANY tier-1
metric to EXECUTIVE with zero further discrimination. The one role that genuinely signals
"statistically flagged as strategic" — `DERIVED_STRATEGIC` — is treated identically to a bare
cost/currency additive fact.

**Gap 3 — most ranking call sites never reach the classifier at all** (see
`ANALYTICS_ENGINE_AUDIT.md`'s system table): `dashboard_intelligence.widget_planner.build_context`
computes its own `ctx.headline` from raw `metric_intelligence` tier/score with zero call to
`classify_metric`; `intelligence_layer.figures._lead_forecast_metric` returns the top tier-1
forecast candidate immediately, before ever consulting the classifier; `query_dashboard.builder.
_lead_with` places Studio `focus_measures` unconditionally ahead of everything, no classification
at all. Three genuinely independent, disagreeing "headline" computations exist across one
generation request.

## The fix — ONE deterministic executive ranking, no special cases

1. **`executive_metric_intelligence/classifier.py` branch 4 tightened**: an unauthored metric
   only auto-promotes to EXECUTIVE when `metric_intelligence` itself flagged it
   `MetricRole.DERIVED_STRATEGIC` (its own explicit "this is a computed strategic measure" signal
   — Revenue, Margin, GMV-style derived facts). Every other unauthored tier-1 role (currency-
   additive, operational-volume, count) is classified BUSINESS instead — a real, principled
   downgrade in the BURDEN OF PROOF (an authored concept must earn Executive; an unauthored one
   only inherits it from metric_intelligence's own strongest, already-curated signal), not a
   name-based exception for any specific metric.
2. **`hierarchy_preferred_headline()` changed from a floor to a ranking**: instead of firing only
   when `default`'s class is un-protected, it now ALWAYS checks whether a strictly higher-class
   candidate exists anywhere in the ranking (`CLASS_ORDER`: Executive > Business > Operational >
   Structural > Technical) and prefers it — implementing Task 2's literal instruction ("Executive
   KPI ↓ Business KPI ↓ Operational KPI ↓ Structural KPI ↓ Technical KPI") as an actual total
   order, not merely a worst-case exclusion.
3. **The three bypassing ranking sites now consult the SAME classifier output**:
   `dashboard_intelligence.widget_planner.build_context`'s headline pick and `intelligence_layer.
   figures._lead_forecast_metric`'s tier-1 shortcut both now route through
   `executive_metric_intelligence.hierarchy_preferred_headline()` before accepting a default,
   instead of computing an independent answer. `query_dashboard.builder._lead_with`'s
   `focus_measures` lead-in is unchanged for EXPLICIT user requests (the user asking for a
   specific metric is a legitimate override), but the KPI ROW's non-focus fill continues to run
   through `plan_kpis`'s existing classifier-based filter.

Full before/after validation: `DOMAIN_ANALYTICS_QUALITY_REPORT.md` and
`EXECUTIVE_INTELLIGENCE_V2_REPORT.md`.
