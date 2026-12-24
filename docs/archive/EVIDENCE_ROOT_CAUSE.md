# Evidence Root Cause

Why forecast/risk/driver/recommendation/objective coverage was sparse, and the architecture used
to expand it without touching ranking or rendering.

## Forecast — `metric filtered` (a narrow, render-facing candidate selector)

`query_dashboard/forecast_enrich.py::select_forecast_measures(model, catalog, ranking, cap=4)`
computes the forecast dict `RequestIntelligence.forecasts` (== `ca.forecasts`, the SAME dict
`query_dashboard/builder.py`'s `_render_forecast_section` renders KPI tiles from). It selects only
the headline + `MetricRole.COUNT` candidates, capped at 4. Every other candidate — every ratio,
every operational measure — was simply never asked for. The underlying
`ForecastOrchestrator.get_forecasts` → `connector_forecasting.forecast_semantic` is
**additivity-agnostic**: it forecasts whatever time series the semantic runtime produces for a
named measure and returns a graceful `_unavailable(..., reason=...)` when it can't, regardless of
the measure's role. The cap-4/COUNT-only filter is a deliberate "worth forecasting" heuristic
layered on top of a technically general capability, not a hard technical limitation — confirmed by
reading `forecast_orchestrator.py` (no additivity/role check anywhere in it).

**Root cause category: metric filtered (deliberately narrow candidate selection), not metric
unsupported.**

## Driver / Risk / Recommendation — `architecturally single-metric by design`

`driver_engine.build_drivers`, `risk_engine.build_risks`/`risks_from_bundle`, and
`recommendation_engine.build_recommendations`/`recommendations_from_bundle` were all built (Phase
29B.1/29B.2/29B.3) to answer "why did THE HEADLINE change, and what should leadership do about
it" — decision support around one chosen metric, not a KPI-wide sweep. `build_drivers` internally
resolved `_lead_metric(registry, ranking)` with no override; `build_risks`/`build_recommendations`
already accepted an explicit `lead_metric=` override (used internally when the recommendation
engine anchors to whichever metric a risk concerns — Sprint 1's own diversity fix), so those two
needed no interface change, only a caller that loops over more metrics.

**Root cause category: driver/risk/recommendation engine limitation (single-metric scope by
design), not evidence-unsupported** — the per-metric computation itself is general; nothing
inside `_concentration_or_forecast_risk`, `_growth_recs`, or `decompose_by_dimension` assumes
"this is the headline."

## Business Objective — genuine configuration gate, not a bug

`executive_business_reasoning.objective_engine.executive_objectives(adapter)` requires
`pack_for(adapter)` to resolve a Knowledge Pack, which requires `adapter.is_available`, which
requires the `EKL_NARRATIVE_ADAPTER` environment variable to be truthy. It is unset in the running
`aibi_backend` container — confirmed live (`os.environ.get("EKL_NARRATIVE_ADAPTER")` → `None`).
This is an **explicit, deliberate design choice**, not an oversight: `enterprise_knowledge.
context.narrative_adapter.adapter_enabled()`'s own docstring states "Off unless explicitly
truthy... so with no configuration the narrative path is untouched (byte-identical)" — a staged
rollout gate.

Notably, `qa_engine/runner.py` **force-enables** `EKL_NARRATIVE_ADAPTER=true` for its own QA
benchmark runs (`os.environ["EKL_NARRATIVE_ADAPTER"] = "true"`, lines 48 and 180) — proof the
mechanism is fully functional and already exercised elsewhere in this codebase; this is not a
"maybe it works" question.

**Root cause category: configuration issue (adapter unavailable in this deployment) — confirmed
genuine, not a bug.** Not repaired this sprint: `executive_metric_intelligence.classifier.
classify_metric` (headline ranking) ALSO reads `find_authored_kpi(name, adapter)` gated on the
identical flag — flipping it globally would change which candidates classify as EXECUTIVE/BUSINESS
vs. unauthored-fallback, which would change `hierarchy_preferred_headline`'s eligibility sets and
very likely change some of the 14 domains' headlines. This sprint's own hard constraint
("Ranking behaviour UNCHANGED") makes that repair objectively out of scope here — see Step 5 of
this sprint's own brief ("Only repair if objectively correct"): it is correct to leave it off, not
incorrect to have found it off. Flagged as a clean candidate for the future headline-optimization
sprint this mission itself anticipates.

## The architecture used to expand coverage without touching ranking or rendering

Two hazards had to be avoided, both confirmed live before writing any code:

1. **Rendering hazard**: `query_dashboard/builder.py::_render_forecast_section` iterates
   `forecasts.keys()` and renders a "Projected {m}" KPI tile for every entry that clears its own
   quality gate. `schema_assembler/memo_builder.py` similarly pads its metric table from
   `registry.figures` when the insight-ranked list runs short. Naively broadening the SHARED
   `RequestIntelligence.forecasts` dict or the SHARED `bundle.figures` registry would have added
   new dashboard tiles and changed memo content — a rendering change, forbidden by this sprint's
   brief.
2. **Ranking hazard**: `executive_metric_intelligence.importance.score_business_importance`
   reads `bundle.figures` (`forecast_relevance`) and `bundle.risks` (`risk_contribution`)
   directly, and this score feeds `hierarchy_preferred_headline`'s tie-break sort. Enriching those
   SAME shared objects with more evidence would have handed some Operational candidates a
   nonzero score they don't have today — the Headline Ranking Audit's own sensitivity analysis
   already showed several domains sit on exact ties that any new signal could break differently.

**Resolution**: a new, additive package, `evidence_coverage/` (`models.py` + `engine.py`),
computes forecast/driver/risk/recommendation evidence for up to 25 ranked candidates per domain
(covering every canonical domain's full candidate count; max observed is 21) by calling the
EXACT SAME generator functions (`ForecastOrchestrator.get_forecasts`, `driver_engine.build_drivers`
with a new optional `metric=` override, `risk_engine.build_risks`/`recommendation_engine.
build_recommendations` via their existing `lead_metric=` override) — and stores the result in a
NEW field, `EvidenceCoverage`, on `RequestIntelligence.evidence_coverage` /
`CanonicalExecutiveAnalysis.evidence_coverage`. Nothing else in the codebase currently reads this
field — confirmed by grep, and empirically by regenerating all 14 canonical domains before and
after and finding **14/14 identical headlines** (`EVIDENCE_COVERAGE_REPORT.md`). `driver_engine.
build_drivers`'s new `metric` parameter defaults to `None`, preserving its exact previous behavior
for every existing caller.

This is explicitly a side channel, not a wiring — per this sprint's closing line, "a future
headline optimization sprint will use this richer evidence."
