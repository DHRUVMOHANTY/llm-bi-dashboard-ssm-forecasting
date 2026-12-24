# RFC-002 — Pipeline Consumers

For each evidence producer, every downstream consumer found by direct code reading (grep for
`.drivers` / `.risks` / `.recommendations_v2` across `services/backend`, then read each hit). Read
only — nothing below was modified.

## driver_engine.build_drivers

Called from exactly one production site: `intelligence_layer/__init__.py::build_semantic_intelligence`
(line 214) — `_safe_build_drivers(config, registry=registry, ranking=ranking, model=model,
findings=fb.findings)`, no `metric=` passed, so it resolves via `driver_engine.engine._lead_metric`,
which checks `registry.lead_forecast_metric` first. Result becomes `bundle.drivers`.

```
driver_engine.build_drivers(metric=None → resolves to registry.lead_forecast_metric)
  └─ bundle.drivers
       ├─ risk_engine.build_risks           (mdrivers = filter(d.metric == lead_metric))
       ├─ recommendation_engine.build_recommendations (mdrivers = same filter)
       ├─ decision_layer.engine._driver_card   (rendered verbatim — RFC-001 does not touch this)
       ├─ decision_layer.engine._situation_line (fallback only, when no drivers exist)
       ├─ qa_engine.checks.check_traceability / check_causal_validity (self-consistency, see below)
       ├─ analytics_evaluation.driver_evaluator.evaluate_drivers (F007/F014 — per-driver evidence/
       │    confidence/contribution_pct bounds; reads each driver's OWN fields, never compares
       │    against the headline — metric-agnostic, unaffected by which metric a driver names)
       ├─ analytics_evaluation.metric_selection_evaluator.evaluate_metric_selection (F012 — DOES
       │    compare driver/risk/rec metrics against dash.headline; see "Live consumer" below)
       ├─ analytics_evaluation.duplication_evaluator (F019 — repeated-sentence text check,
       │    metric-agnostic)
       ├─ analytics_evaluation.business_objective_evaluator (keyword-scans driver/risk evidence
       │    text for business-language coverage — metric-agnostic)
       └─ narrative_graph.compose_from_decision_layer (reads the RENDERED decisionLayer dict, i.e.
            already inherits whatever decision_layer_block emitted — not a second, independent read
            of bundle.drivers)
```

Also a SECOND, additive call site: `evidence_coverage/engine.py::build_evidence_coverage` calls
`driver_engine.engine.build_drivers(config, metric=m, registry=figures, ranking=ranking, model=model,
findings=findings)` for every one of up to 25 ranked candidate metrics — **including, empirically
verified, `ca.metric` itself on all 4 currently-mismatched domains** (see `ITEM3_IMPACT_ANALYSIS.md`).
This produces a SECOND, correctly-anchored driver list per domain that nothing in the render path
currently reads (`evidence_coverage`'s own docstring: "NOT read by ranking or any renderer").

## risk_engine.build_risks

Called from `intelligence_layer/__init__.py::assemble_intelligence` (line 120, via
`risk_engine.risks_from_bundle(bundle, ranking=ranking, polarity=polarity, adapter=adapter)`) — no
`lead_metric=` passed, resolves via `risk_engine.engine._lead_metric(figures, drivers, ranking)`,
which checks `figures.lead_forecast_metric` first, then falls back to the first driver's own metric
(itself already `registry.lead_forecast_metric`-anchored — never an independent second opinion).
Result becomes `bundle.risks`.

```
risk_engine.build_risks(lead_metric=None → figures.lead_forecast_metric)
  └─ bundle.risks
       ├─ recommendation_engine.build_recommendations (mrisks = filter(r.metric == lead_metric);
       │    ALSO: _mitigation_recs can anchor a recommendation to a DIFFERENT metric than the lead
       │    when a risk on another KPI outranks it — Executive Quality Sprint 1's fix. The only
       │    place in this whole chain where a card's metric is not forced to equal the lead.)
       ├─ decision_layer.engine._risk_card    (rendered verbatim)
       ├─ qa_engine.checks.check_risk_quality  (self-consistency: metric+evidence+impact all
       │    present and impact text names the metric — metric-agnostic, doesn't compare to headline)
       ├─ qa_engine.checks.check_consistency(bundle, briefing, decision_pkg, metric=ca.metric) —
       │    filters risks/recs by `r.metric == metric` BEFORE checking risk-vs-rec direction
       │    contradiction. On a mismatched domain this filter finds ZERO risks (they're all
       │    anchored to the wrong metric), so the whole check block is skipped — `applicable`,
       │    not failing. This is WHY RFC-001's regression pass found QA byte-identical: not
       │    because QA doesn't consume risks, but because its metric-alignment check goes
       │    silently inert exactly on the domains where the mismatch exists.
       ├─ analytics_evaluation evaluators — same set as driver_engine above
       └─ narrative_graph.compose_from_decision_layer (via the rendered dict, as above)
```

Second additive call site: `evidence_coverage/engine.py` — `risk_engine.engine.build_risks(...,
lead_metric=m, ...)` per candidate, same as drivers above.

## recommendation_engine.build_recommendations

Called from `intelligence_layer/__init__.py::assemble_intelligence` (line 124, via
`recommendation_engine.recommendations_from_bundle(bundle, ranking=ranking, adapter=adapter)`) — no
`lead_metric=`, resolves via `recommendation_engine.engine._lead_metric(figures, drivers, risks,
ranking)`, same `figures.lead_forecast_metric`-first priority. Result becomes
`bundle.recommendations_v2`.

```
recommendation_engine.build_recommendations(lead_metric=None → figures.lead_forecast_metric)
  └─ bundle.recommendations_v2
       ├─ decision_layer.engine._rec_card     (rendered verbatim)
       ├─ qa_engine.checks.check_recommendation_quality (self-consistency, metric-agnostic)
       ├─ qa_engine.checks.check_forecast_quality(bundle, decision_pkg, metric=ca.metric) —
       │    `has_rec = any(r.metric == metric for r in recs) or bool(decision_pkg.recommended_action)`.
       │    On a mismatched domain the first clause is always False; the check still passes IF
       │    decision_pkg carries its own recommended_action (a separate Phase 37 object, out of
       │    this audit's scope) — otherwise this, too, goes silently inert rather than failing.
       ├─ analytics_evaluation evaluators — same set as above
       └─ narrative_graph.compose_from_decision_layer (via the rendered dict)
```

Second additive call site: `evidence_coverage/engine.py` — same pattern, `lead_metric=m` per
candidate.

## forecast pool (query_dashboard.forecast_enrich.select_forecast_measures → forecasts_for)

```
select_forecast_measures(model, catalog, ranking, cap=4)
  └─ build_context(model, catalog, ranking, primary_time_dim)   ← NO adapter, NO evidence_coverage
       .headline                                                (a THIRD, independent metric pick)
  └─ [ctx.headline, *COUNT-role metrics][:4]                    ← the candidate pool
  └─ forecasts_for() → ForecastOrchestrator.get_forecasts(candidates)
       └─ forecasts: dict[metric, ForecastResult]
            ├─ intelligence_layer.figures.build_figure_registry
            │    └─ _lead_forecast_metric(forecasts, ranking, adapter) → registry.lead_forecast_metric
            │         (THE Origin metric every driver/risk/rec engine above defers to)
            ├─ decision_layer.engine._forecast_outlook (reads forecasts[lead] directly — this is
            │    the one artifact RFC-001 already fixed by supplying an explicit `metric=`)
            └─ schema_assembler.presentation_builder._build_forecast_slide (direct read, unfixed —
                 out of RFC-001's scope, not investigated further here; audit-only mission)
```

## Live consumer that DOES compare metric names against the headline today: F012 over-focus

`analytics_evaluation/metric_selection_evaluator.py::evaluate_metric_selection` builds
`refs = [dash.headline] + driver_metrics + risk_metrics + rec_metrics` and flags F012 when one
metric accounts for >70% of references. Verified live: on Manufacturing today, `refs` is
`[Wip Inventory Turns, Record Count×4, Record Count×1, Record Count×2]` — 8/9 = 88.9% "Record
Count" → **F012 already fires on this domain today**, for a reason distinct from (but adjacent to)
this whole audit's finding: not because a single KPI is genuinely over-emphasized, but because 8 of
9 references are the WRONG KPI. Re-anchoring evidence to `ca.metric` (Item 3, or its evidence_coverage
swap-in alternative — see `ITEM3_IMPACT_ANALYSIS.md`) would change F012's *reason* for firing (now
9/9 = 100% "Wip Inventory Turns," all correct) but likely would NOT clear the flag itself, since
concentration, not correctness, is what F012 measures. Worth stating plainly so Item 3 is not
oversold as a fix for this evaluator.

## Modules read but confirmed NOT live production consumers (dormant / meta-analysis only)

- `presentation_planner/` (Phase 46) — confirmed dormant/unwired in prior-session memory
  ([[project_phase46_presentation_planner]]); imported by `narrative_graph`'s own wiring, not a
  second independent reader of `bundle.drivers`.
- `analytics_root_cause/driver_trace.py`, `analytics_root_cause/failure_attributor.py` — Phase 71's
  own meta-analysis tooling, attributing Phase 70's *findings* (not raw bundle data) to modules —
  reads `analytics_evaluation`'s output, not `bundle.drivers` directly.
- `strategic_intelligence/dependency_detector.py` — the `.drivers`/`.risks` hit was a docstring
  type-hint (`bundle : AnalyticsBundle (or any namespace with .risks and .drivers)`), not an actual
  attribute access in this audit's read-through.

## Summary: is any of this "independent selection"?

No. Every driver/risk/recommendation card in every domain, in every one of the 14 domains captured,
carries the SAME metric as `registry.lead_forecast_metric` — never a metric independently chosen by
the driver, risk, or recommendation engine itself. The one narrow exception (`_mitigation_recs`
anchoring to a differently-ranked risk's metric) was not observed to actually diverge in any of the
14 live captures. This means the fix surface is a single value (`registry.lead_forecast_metric`),
not 14 independent per-artifact bugs — consistent with `RENDERING_COHERENCE_AUDIT.md`'s original
"two camps" finding, now confirmed at the evidence-generation layer specifically, not just at
render time.
