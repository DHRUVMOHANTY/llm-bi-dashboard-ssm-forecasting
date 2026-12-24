# Business Causality Audit — v2.0 (Task 3)

## Does driver selection rely on correlation, importance, variance, or business reasoning?

Traced fully (`driver_engine/engine.py`, `entity_intelligence/`): **neither correlation nor a
learned/statistical relationship — every driver is produced by one of two deterministic,
same-metric decompositions**:

1. **Dimension decomposition** (`decompose_by_dimension`) — splits metric X's own Δ across ONE
   dimension's values (e.g. Revenue by Country). This is always a within-metric breakdown; it
   cannot pair two different metrics.
2. **PVM (price-volume-mix) decomposition** (`pvm_decompose`) — splits metric X's Δ into a
   volume-effect and a rate-effect using a *companion volume measure*, selected purely by static
   `MetricRole == OPERATIONAL_VOLUME` metadata (additivity/format-hint driven,
   `metric_intelligence/engine.py`) — never by correlation or co-movement with X.

`entity_intelligence`'s root-cause attribution (Phase 35) is likewise strictly single-metric: one
`metric` field threaded through `AttributionResult`/`EntityCause`, broken down by dimension member
only. **Neither system can construct a cross-metric pairing today** (e.g. "CLV → Record Count").
`recommendation_engine` does zero independent driver computation of its own — it only consumes
`Driver` objects already built upstream, so it cannot introduce a cross-metric pairing either.

**Conclusion on the specific observed symptom ("CLV used as a driver of Record Count")**: this
cannot originate in driver/entity selection as currently built. It must originate downstream, in
whatever surface/narrative/label-mapping layer displays a driver's `metric` string (not traced to
its exact source in this pass — flagged below as a genuine open follow-up, not silently assumed
fixed).

## The real, fixable gap: no business-validity gate on causal claims exists, but the authoring does

`business_plausibility/semantics.py` (Ruleset 3) is the only existing check that touches causal
narrative text — and it is a **curated keyword/text-pattern table** (4 hard-coded templates: cost
→ capability, growth → leadership, spend → loyalty, volume → quality) operating on rendered
sentences, not on the actual `Driver.metric`/target-metric pair. There is no whitelist/blacklist
of valid `(driver_metric, target_metric)` relationships anywhere in the runtime.

**But the authoring for exactly this already exists and is unused.** Every domain pack's
`narratives.json` carries a `kpi_dependency_graph` — e.g.
`knowledge/organizations/generic/hr/narratives.json`: `"payroll_cost": ["headcount",
"job_grade"]`, `"employee_retention_rate": ["employee_engagement_score", "internal_mobility_rate",
"employee_satisfaction"]`. A repo-wide search confirms **zero Python references** to
`kpi_dependency_graph` — it is authored, valid, domain-specific causal-relationship data sitting
completely dead.

## The fix — activate the authored dependency graph as a live validity gate (Task 4)

New rule, added to `business_plausibility` (the existing "rule reused by both live sanitization
and offline audit" package): for any driver/attribution claim `(driver_metric → target_metric)`,
resolve both metrics to their authored `concept_id` (via the same lookup `find_authored_kpi`
already uses) and check whether `driver_metric`'s concept_id appears in `target_metric`'s
authored `kpi_dependency_graph` entry (or vice versa — the graph is not always symmetric, so both
directions are checked). Business-VALID relationships (Retention → CLV, Revenue → Profit,
Downtime → OEE, Inventory → Fill Rate — all mission-named examples) are literally present in the
authored graphs already; an invalid relationship (CLV → Record Count, Payroll → Capability,
Revenue → Employee Satisfaction unless explicit evidence) has no entry and is rejected — a
DETERMINISTIC, per-domain, already-authored gate, never a hardcoded metric-pair exception.

When a metric's concept has no authored dependency-graph entry at all (common for structural/
technical metrics, and for domains/concepts not yet fully authored), the check is honestly `n/a`,
never silently passing OR silently failing — consistent with this project's established
"empty/absent evidence ≠ a defect" convention throughout `qa_engine`.

This satisfies Task 4's literal requirement — **both** business relationship (the authored graph)
**and** statistical evidence (the driver/attribution's own existing confidence/materiality gates)
must hold — without inventing a new causal ontology or hardcoding any specific metric pair.

## Driver Intelligence (Task 5) — Mechanism/Evidence/Magnitude/Confidence

`Driver` objects already carry `contribution_pct` (magnitude), `confidence`, and an `explanation`
string — but the explanation is a templated restatement of the numbers ("X contributed Y% of the
change"), never a stated business MECHANISM (why would this relationship exist at all). The fix:
when the new dependency-graph validity check confirms a relationship is authored-valid, surface
the pack's own authored mechanism — every dependency-graph domain's `narratives.json` sits
alongside `kpis.json` entries that already carry `typical_causes`/`business_impact` per KPI (e.g.
HR's `employee_attrition_rate`: `"typical_causes": "Engagement, pay, manager, market, workload."`)
— append this as the driver's MECHANISM clause. This reuses already-authored content rather than
generating new text, consistent with the mission's "no new LLM reasoning" constraint.

## What remains a genuine open question, not silently closed

The exact downstream mechanism that could produce a mislabeled cross-metric pairing in a rendered
surface (item flagged above) was not traced to its source in this pass — `driver_engine` and
`entity_intelligence` are confirmed clean, but the full render/label-mapping chain
(`insight_graph`, `narrative_enrichment`, `surface_adapter`) was not exhaustively checked for this
specific failure mode. The new dependency-graph gate (above) provides a real backstop regardless
of where the mislabeling originates — any cross-metric claim reaching a rendered surface, from
whatever source, is now checked against the authored graph before being trusted — but the
root-cause trace for this ONE specific symptom is marked incomplete rather than claimed solved by
inference.
