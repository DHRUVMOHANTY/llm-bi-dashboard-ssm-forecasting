# Pipeline Trace

Traces the selected executive headline metric through every stage named in the mission brief, for
the real production pipeline as it stands today (post Production Integration). Audit-only — no
files in this trace were modified. Verified by direct code reading of every call site plus live,
real generation (single-surface for all 14 canonical domains, full-package spot-check for 2).

## The headline is not one value — it is (at least) five independently-computed values

```
Canonical Analysis (ca.metric)
        │
        │  studio_session/orchestrator.py::_build_canonical_analysis, line 377
        │  = _headline_from_ranking(ca.ranking, ca.bundle, adapter, evidence_coverage=ca.evidence_coverage)
        │  THE authoritative, evidence-aware pick (Production Integration sprint). Computed in
        │  Phase 59A — AFTER Phase 28's bundle/figures/drivers/risks/recommendations already exist.
        │
        ├──▶ CORRECTLY propagated (all explicitly receive metric=ca.metric):
        │      entity_intelligence.analyze_root_cause(config, ca.metric)
        │        └─▶ executive_narrative.build_narrative_authority(root_cause, ...)
        │              └─▶ ca.narrative_authority.headline  ── the HEADLINE TEXT string
        │                    └─▶ schema["headline"] on dashboard, memo, AND presentation
        │                        (all three verified byte-identical live, 2-domain spot-check)
        │      executive_business_reasoning.reason(bundle, metric=ca.metric, ...)   (Phase 69 EBRE)
        │      semantic_enrichment.ground_narrative(authority, enrichment, metric=ca.metric)  (Phase 43)
        │      decision_intelligence.build_decision_package(metric=ca.metric, ...)  (Phase 37)
        │
        └──▶ NEVER propagated (these are built EARLIER, in Phase 28, before ca.metric exists,
             or by a structurally separate module that never receives it):

Dashboard Builder (query_dashboard/builder.py)
        │
        ├─ KPI Tile row  ◀── dashboard_intelligence/section_planner.py::plan_kpis(ranking, intent)
        │                    Tier/MetricRole rule engine. Does NOT call classify_metric or
        │                    hierarchy_preferred_headline AT ALL — predates Phase 67A entirely.
        │                    2nd, wholly independent selection mechanism.
        │
        ├─ Widget Planner (dashboard_intelligence/widget_planner.py::build_context)
        │    │  called at query_dashboard/builder.py:155 — NO bundle, NO evidence_coverage
        │    └─▶ ctx.headline  ── 3rd independent hierarchy_preferred_headline() call
        │          ├─▶ breakdown CHARTS ("{ctx.headline} by {dim}", yAxis = ctx.headline)
        │          └─▶ an "is this KPI the headline" annotation passed alongside kpi_measures
        │              (silently a no-op when ctx.headline isn't among plan_kpis' own output —
        │              exactly what happens on Manufacturing/CRM)
        │
        ├─ Forecast Section
        │    │  query_dashboard/forecast_enrich.py::select_forecast_measures(model, catalog, ranking)
        │    │  calls build_context() AGAIN — NO bundle, NO adapter (even less informed than
        │    │  the widget_planner call above) — 4th independent call, seeds a ≤4-item
        │    │  candidate pool: [ctx.headline, *count_role_metrics]
        │    │       │
        │    │       ▼
        │    │  intelligence_layer/figures.py::_lead_forecast_metric(forecasts, ranking, adapter)
        │    │  5th independent hierarchy_preferred_headline() call, restricted to the narrow
        │    │  pool above — sets registry.lead_forecast_metric ("Camp 2")
        │    └─▶ forecast widget, top-level `forecast[]` block
        │
        └─ decisionLayer block  ◀── decision_layer/engine.py::decision_layer_block(bundle, ranking)
             takes NO metric parameter at all. Internally calls its OWN _lead_metric(figures,
             drivers, risks, ranking) — reads registry.lead_forecast_metric FIRST (Camp 2).
             bundle.drivers / bundle.risks / bundle.recommendations_v2 were themselves ALREADY
             built in Phase 28 (intelligence_layer/__init__.py) anchored to registry.lead_forecast_metric
             (driver_engine / risk_engine / recommendation_engine each have their OWN local
             _lead_metric fallback — 3 more duplicated copies of the same fallback logic — all of
             which check figures.lead_forecast_metric first, so they resolve to Camp 2, not
             independent values).
             └─▶ drivers, risks, recommendations, forecastOutlook cards

Executive Summary (schema_assembler/memo_builder.py)
        ├─ headline text: same ca.metric-anchored narrative chain as the dashboard — CORRECT
        │   (verified live, byte-identical)
        └─ decisionLayer block: schema_assembler/memo_builder.py:268 calls the SAME
           decision_layer_block(bundle, ranking) on the SAME bundle object as the dashboard
           → byte-identical drivers/risks/recommendations/forecastOutlook, including whichever
           metric they're wrongly anchored to (verified live, byte-identical to the dashboard)

Presentation (schema_assembler/presentation_builder.py)
        ├─ title/StoryPlan-act headline: act.headline, sourced from the same ca.metric chain — CORRECT
        ├─ decisionLayer-derived slides: presentation_builder.py:862,912 call the SAME
        │  decision_layer_block(bundle, ranking) — byte-identical to dashboard/memo (verified live)
        └─ forecast slide (_build_forecast_slide, line 493-500) and title-context forecast-
           availability check (line 788-791): DIRECT reads of registry.lead_forecast_metric,
           bypassing decision_layer entirely — a 6th consumer of the same Camp-2 value.
```

## What this means in one sentence

There are two internally-consistent "camps" — **Camp 1** (`ca.metric`, evidence-aware, built in
Phase 59A, correctly threaded into headline text / root cause / EBRE / narrative grounding /
decision intelligence) and **Camp 2** (`registry.lead_forecast_metric`, built in Phase 28 before
Camp 1 exists, feeding drivers/risks/recommendations/forecastOutlook identically across dashboard,
memo, and presentation) — plus **two additional, wholly independent mechanisms** that
consult neither camp: `plan_kpis` (KPI tile row) and the widget-planner's own `ctx.headline`
(breakdown charts). When Camp 1 and Camp 2 agree (the common case — 10/14 domains in this audit),
every surface is coherent. When they diverge (4/14 domains), the headline text says one thing and
every drivers/risks/recommendations/forecast card across all three rendered surfaces says another —
consistently with each other, just not with the headline.

Full empirical matrix: `COHERENCE_MATRIX.md`. Full root-cause detail per divergence:
`ROOT_CAUSE_ANALYSIS.md`. Full ownership map: `MODULE_OWNERSHIP.md`.
