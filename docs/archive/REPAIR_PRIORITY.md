# Repair Priority

Recommendations only — nothing in this document was implemented this sprint. Each item names the
exact file/function change a future sprint would make, estimates risk/complexity/impact/regression
risk, and this sprint's own recommended order. Ordering logic: fix the highest-leverage, lowest-risk
item first (item 1 alone resolves the majority of the measured incoherence), and treat items with
real regression risk (touching `driver_engine`/`risk_engine`/`recommendation_engine`'s generation
timing) as separate, later, more carefully-tested work.

## Item 1 — Give `decision_layer_block` an optional `metric` override

**What**: add `metric: str | None = None` to `decision_layer.engine.decision_layer_block` and
`build_decision_layer`; when supplied, pass it into `_lead_metric`'s call sites (or short-circuit
`_lead_metric` entirely) instead of always falling back to `figures.lead_forecast_metric`. Thread
`ca.metric` into its three call sites (`query_dashboard/builder.py:380`,
`schema_assembler/memo_builder.py:268`, `schema_assembler/presentation_builder.py:862,912`) exactly
the way `decision_intelligence.build_decision_package` already receives it.

**Risk**: Low. Purely additive parameter (mirrors the pattern the Evidence Coverage Sprint already
used for `driver_engine.build_drivers`'s `metric=` param) — every existing caller that doesn't pass
it keeps today's exact behavior.

**Complexity**: Low. One new parameter, one function signature change, three call-site edits (all
already have `ca.metric` in scope where they're invoked — verified: `_generate()` in
`studio_session/orchestrator.py` receives the full `canonical` object memo/presentation builders read
from).

**Expected benchmark impact**: Directly fixes the decisionLayer column of the coherence matrix
(9/13 → likely 13/13 evaluable) across all three surfaces simultaneously, since they share one call.
Does not touch `bundle.drivers`/`bundle.risks`/`bundle.recommendations_v2` themselves (see Item 3) —
only which metric's cards are labeled/ordered as "the lead" within the SAME already-generated list,
so it fixes coherence for a domain where the right metric's driver/risk/rec ALREADY exists in the
bundle under a different rank, but does not manufacture new evidence for a metric the bundle never
covered.

**Regression risk**: Low — additive, default-`None`, no change to any existing caller's output.

## Item 2 — Give `intelligence_layer/figures.py::_lead_forecast_metric` and the widget-planner calls the same `evidence_coverage` input `ca.metric`'s call site has

**What**: two sub-changes, same shape as the one-line kill switch documented in
`ROLLBACK_PLAN.md` for the Production Integration sprint, run in reverse:
(a) `query_dashboard/builder.py:155`'s `build_context(...)` call gains `bundle=` (already computed
by this point in the request) so its `hierarchy_preferred_headline` call is at least as informed as
the canonical one; (b) `query_dashboard/forecast_enrich.py`'s `select_forecast_measures` needs an
`adapter`/`bundle` parameter threaded from its own caller (`forecasts_for`), which currently has
neither — a slightly larger change since `forecasts_for` is called very early (before a bundle
necessarily exists) and may need to accept an already-built bundle/adapter as an optional
pass-through rather than building one fresh.

**Risk**: Medium. This is exactly the class of change the Production Integration mission's own
"do not modify dashboard rendering" rule was written to guard against — `ctx.headline` also drives
chart selection and forecast-candidate selection, both real rendering decisions. Any change here
needs the same "regenerate all 14 domains twice, compare real-to-real" discipline the Production
Integration sprint used, not a code-only review.

**Complexity**: Medium — `select_forecast_measures`'s early call timing (before `evidence_coverage`
exists at all, structurally) means this sub-change may require moving evidence_coverage's own
build earlier in the pipeline, or accepting that the forecast candidate pool stays evidence-unaware
even after this fix (a partial, not full, resolution).

**Expected benchmark impact**: Fixes the Primary Chart / Forecast Section mismatch (Finance) and
narrows Mismatch 1's blast radius for the other 3 domains at its source, rather than only patching
the display layer (Item 1).

**Regression risk**: Medium — touches chart title/yAxis selection and which metrics get forecasted
at all, both directly rendering-visible.

## Item 3 — Re-anchor `bundle.drivers`/`bundle.risks`/`bundle.recommendations_v2` generation itself to `ca.metric`

**What**: the deepest fix — move driver/risk/recommendation generation (currently Phase 28, before
headline selection) to AFTER `ca.metric` is computed (Phase 59A), or re-run them once `ca.metric` is
known and it differs from the Phase-28 default.

**Risk**: High. This is a genuine pipeline reordering — Phase 28 (`intelligence_layer/__init__.py`)
currently runs once, synchronously, before `_build_canonical_analysis` even starts. Moving driver/
risk/recommendation generation later changes the shape of `RequestIntelligence` itself and could
affect every one of `intelligence_layer`'s other consumers (this audit found `driver_engine`/
`risk_engine`/`recommendation_engine` are also read by `insight_graph`, `qa_engine`, and others not
enumerated here — a full consumer audit would be needed before touching this).

**Complexity**: High.

**Expected benchmark impact**: Would generate a driver/risk/recommendation set for a domain's ACTUAL
headline metric, not just relabel existing evidence for a different metric under the right name
(the gap Item 1 leaves: on Manufacturing, Item 1 alone would still show "Record Count" driver cards
labeled as belonging to "Wip Inventory Turns" unless real Wip-Inventory-Turns evidence exists
elsewhere in the bundle — worth checking before promising this as a full fix). This is the only item
that would generate genuinely NEW, correctly-anchored evidence rather than re-pointing to what
already exists.

**Regression risk**: High. Not recommended without its own dedicated, isolated sprint with the same
zero-regression discipline as Production Integration.

## Item 4 — Retrofit `plan_kpis` to consult the Executive Metric Hierarchy

**What**: add a check inside `dashboard_intelligence/section_planner.py::plan_kpis` (or a
post-filter after it runs) that guarantees `ca.metric` (or `ctx.headline`, once Item 2 makes it
trustworthy) is included in the KPI row when it's a valid candidate at all, even if `plan_kpis`'
own tier/role rules would otherwise exclude or under-rank it.

**Risk**: Medium — `plan_kpis` has its own, deliberately curated exclusion rules (documented in its
own docstring: no PER_UNIT/RATIO_RAW/OTHER, no demoted vanity counts) built from real, hard-won
fixes (Phase 42's "Unit Price buried Revenue" finding). Forcing `ca.metric` in regardless of those
rules risks reintroducing exactly the kind of KPI-row pollution those rules were built to prevent,
if `ca.metric` and `plan_kpis`' exclusion criteria are ever in tension for a legitimate reason (not
observed in this 14-domain sample, but not ruled out either).

**Complexity**: Low-Medium.

**Expected benchmark impact**: Fixes the KPI Tiles column (CRM, Manufacturing) directly.

**Regression risk**: Medium — same caution as Item 2's "this changes what actually renders."

## Recommended order

**1 → 2 → 4 → 3.** Item 1 is unambiguously safe, additive, and fixes the majority of the measured
matrix on its own (the decisionLayer column, shared by 3 surfaces). Item 2 and Item 4 are
independent of each other and of Item 1, each fixing one further column, both requiring the
regenerate-twice-and-compare validation discipline before shipping. Item 3 should not be attempted
until 1/2/4 are shipped and re-measured — it may turn out to be unnecessary if Items 1+2+4 already
close most of the gap, and it carries by far the highest regression risk of the four.

**Not recommended at all, based on this audit**: a blanket "always pass ca.metric everywhere"
sweep. Several of these call sites (`select_forecast_measures`, `_lead_forecast_metric`) run BEFORE
`ca.metric` exists in the request lifecycle — the ordering constraint is real, not just an oversight,
and any fix has to either restructure the pipeline (Item 3, correctly scoped as high-risk) or accept
a narrower, display-layer-only fix (Item 1).
