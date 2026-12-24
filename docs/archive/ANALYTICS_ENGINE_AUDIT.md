# Analytics Engine Audit — v2.0

Complete, read-only audit of the current analytics pipeline, performed before any implementation
per the mission's explicit instruction. Conducted via 7 parallel research passes across the KPI
ranking, driver/causality, recommendation, narrative, forecast/confidence, percentage, and
domain-priority/sanity-gate concerns, each independently verifying file:line behavior rather than
assuming it from memory of prior phases.

## The single root cause behind most "Known Analytics Problems"

**`metric_intelligence`'s tier/score table structurally privileges raw currency-additive
measures over ratio/percentage business KPIs, and `executive_metric_intelligence.classify_metric()`
inherits that bias unchallenged whenever no authored EKL concept resolves the metric.**

Concretely: `metric_intelligence/models.py`'s `ROLE_TIER_SCORE` gives `CURRENCY_ADDITIVE` tier
1/score 88 by construction — regardless of business meaning — while a percentage/rate measure
(Attrition Rate, OEE, Retention Rate) typically lands at a lower tier/score under the same
metadata-only classification (additivity, format hint, aggregation function — never business
importance). `executive_metric_intelligence/classifier.py::classify_metric()`'s branch 3 (an
authored EKL concept resolves) correctly overrides this with real business importance — but
branch 4 (`find_authored_kpi()` returns `None`, which happens whenever the Narrative Adapter is
unavailable — confirmed this session: `EKL_NARRATIVE_ADAPTER` is OFF by default in this
environment — or simply when a metric/domain has no authored pack) falls straight back to
`metric_intelligence`'s tier alone: **tier 1 → EXECUTIVE, unconditionally, whether the metric is
a genuinely strategic derived KPI or simply a raw cost/currency additive fact.**

Because EXECUTIVE is a `PROTECTED` class, `hierarchy_preferred_headline()`'s override search
never fires once a metric lands there — the gate only intervenes when the *default* pick is
Structural/Technical/Operational, never to re-rank an already-"Executive"-labeled candidate
against a genuinely more important one sitting elsewhere in the same ranking. This is why:
- **"Payroll becoming HR headline"** — Payroll Cost is `CURRENCY_ADDITIVE` (tier 1) in
  `metric_intelligence`'s metadata-only view; without an available adapter it auto-classifies
  EXECUTIVE via branch 4, and the gate never checks whether Attrition Rate (HR's true domain
  priority) would have been a better pick.
- **"Currency metrics dominating many domains"** — the same mechanism generalizes: any
  unauthored currency/volume measure outranks unauthored ratio/percentage measures by
  construction, in every domain, every time the adapter is unavailable or the concept is
  unauthored.
- **"Record Count becoming executive headline/forecast headline"** — a distinct, narrower gap:
  `COUNT` role is intentionally NOT tier-demoted for fact-grain counts (a real, separate,
  documented design choice in `metric_intelligence/engine.py` — "the fact-grain Record Count...
  stays a legitimate activity count"), so classification depends entirely on the **name-pattern**
  Structural check in `classify_metric()`'s branch 1/2 — which works wherever it is actually
  consulted, but multiple ranking sites (below) never consult it at all.

## Multiple independent "which metric leads" systems (confirmed, not competing by design)

| System | File | What it decides | Consults `classify_metric`? |
|---|---|---|---|
| `metric_intelligence.build_metric_ranking` | `metric_intelligence/engine.py` | Base tier/role/score for every measure | N/A (source of truth others build on) |
| `executive_metric_intelligence.classify_metric` + `hierarchy_preferred_headline` | `executive_metric_intelligence/` | 5-class business hierarchy + override gate | Is the authority |
| `orchestrator._headline_from_ranking` | `studio_session/orchestrator.py:1237-1271` | Canonical narrative/root-cause headline (`ca.metric`) | Yes, **with adapter** |
| `orchestrator._headline_measure` | `studio_session/orchestrator.py:1293-1300` | Bare-"forecast"-turn focus measure | Yes, but **adapter always `None`** — degrades to branch-4 tier fallback |
| `intelligence_layer.figures._lead_forecast_metric` | `intelligence_layer/figures.py:203-236` | Deck/outlook forecast headline | **No** — returns the top tier-1 candidate immediately, before ever calling `classify_metric`; only consults it (with `adapter=None`) in the no-tier-1-candidate fallback |
| `dashboard_intelligence.widget_planner.build_context` | `dashboard_intelligence/widget_planner.py:83-110` | Dashboard section headline/secondary/profit/margin measures | **No** — pure tier-1 sort by `metric_intelligence` score only |
| `dashboard_intelligence.section_planner.plan_kpis` | `dashboard_intelligence/section_planner.py:90-143` | Executive KPI row order | Structural/Technical only (v1.2 fix) — no Operational-vs-Business/Executive re-ranking |
| `query_dashboard.builder._lead_with` | `query_dashboard/builder.py:46-52` | Merges Studio `focus_measures` in front of everything | **No** — unconditional |
| `schema_assembler.dashboard_builder` (legacy CSV path) | `schema_assembler/dashboard_builder.py:283-295` | KPI selection for the non-connector pipeline | **No** — entirely separate, metadata-only system |

Seven of nine "which metric leads" decision points either skip `classify_metric()` entirely or
call it with no adapter, meaning **branch-4's bias is the effective, load-bearing behavior across
most of the pipeline today, not the edge case its docstring implies.**

## Business causality — structurally cannot cross-pair metrics today (a different finding than expected)

`driver_engine` and `entity_intelligence` are both architecturally **single-metric**: every
`Driver`/`AttributionResult` carries one `metric` field, and the only two mechanisms that produce
a driver (dimension decomposition, PVM volume/rate split) either explain a metric by its OWN
dimension breakdown or pair it with a volume companion selected purely by static `MetricRole`
metadata (never correlation). **A specific bug like "CLV driving Record Count" cannot originate
in driver selection as it exists today** — it would have to originate downstream, in whatever
surface/narrative layer maps a driver's `metric` string onto a displayed label (not traced in
this pass; flagged as a follow-up). What IS confirmed real and fixable: `business_plausibility`'s
only causal-validity check (`semantics.py`, Ruleset 3) is a **curated keyword/text-pattern
table**, not a check against actual metric-pair semantics — and a genuinely authored, per-domain
`kpi_dependency_graph` (valid driver relationships, e.g. HR: `"payroll_cost": ["headcount",
"job_grade"]`) exists in every pack's `narratives.json` and is **completely unused by any runtime
code** — confirmed zero Python references anywhere in the backend.

## Recommendation evidence — a real minimum-signal gate exists, but it is "≥1", not "≥3"

`recommendation_engine::build_recommendations()` requires at least one relevant evidence object
per archetype (a driver, risk, or forecast signal) before generating anything — not zero, but
also not the "3 independent supporting signals" the mission asks for. `qa_engine`'s evidence check
is audit-time scoring, not a generation-time gate. No `Recommendation` object anywhere carries an
owner, timeline, or validation-metric field — those only exist one layer downstream, in
`execution_intelligence`'s `ExecutionPlan`/`ActionItem` (Phase 39), built AFTER the Leadership
Decision is finalized and never feeding back to gate the recommendation itself.

## Narrative composition — every engine composes ONE metric's own sentence; nothing compares two

Across `narrative_authority`, `dashboard_intelligence.build_executive_summary`,
`narrative_enrichment`, and `narrative_ground` — all four confirmed to build templated,
single-metric prose (`"{metric} {direction} to {value}"` plus one authored clause about that same
metric). The one exception, `insight_graph/summary.py::build_executive_narrative()`, DOES chain
Observation→Driver→Implication→Action across signal TYPES (risk/driver/forecast/recommendation)
for one metric — but still never contrasts two dimension-members or two different metrics in one
interpretive sentence (the mission's own "Digital vs Dealer CLV" example). `insight_graph/
relationships.py` does compare metric-to-metric (Revenue vs Profit) via curated rules, but not
dimension-member-to-dimension-member.

## Confidence engine — 3 of 7 named factors are genuinely absent from the score

| Factor | Present in `decision_confidence()`? |
|---|---|
| Business Evidence (entity/forecast/risk/opportunity) | **Present** |
| Forecast Quality | **Present** |
| Statistical Significance (via forecast quality only) | **Present, indirectly** |
| Driver Reliability (`Driver.confidence`) | **Absent** — never imported |
| Traceability (lineage to authored KPI) | **Absent** — exists only in `qa_engine`, unconnected |
| Data Quality (completeness/missing values) | **Absent** — exists only in `trust_layer/entity_quality.py`, unconnected |
| Narrative Consistency | **Absent** — exists only in `qa_engine.check_consistency`, unconnected |

The `sufficient=False` cap is enforced by a separate post-hoc mutation (`_insufficient()`
overwriting the already-computed score), not by threading sufficiency/traceability/data-quality
INTO the formula — so the raw function itself has no structural awareness of them.

## Percentages — a canonical labeling module exists and is completely unwired

`trust_layer/metric_context_registry.py` + `fact_registry/labeling.py` define exactly the
taxonomy the mission asks for (YoY/QoQ/Contribution/Segment-Share/Forecast) and a
`context_label()` function — but zero call sites in `query_dashboard/`, `schema_assembler/`,
`dashboard_intelligence/`, or `executive_narrative/` import it. Most call sites (10+ sampled)
already embed a percentage inside a labeled sentence; the confirmed unlabeled offenders are
`schema_assembler/presentation_builder.py:362` (bare `{magnitude_pct:+.1f}%` regardless of
`Finding.kind`), `presentation_planner/plan.py:137` (bare contribution %), and
`narrative_graph/render_dashboard.py:89` (parenthetical %, no word "contribution"). Separately,
`canonical_facts`'s `INCOHERENT_PCT=100.0` guard is a **flag, not a gate** — it attaches a warning
string but does not null the value; only one consumer (`executive_insight.py`) actually checks it.

## Domain priority — a flat importance score exists; no ordered per-domain priority list exists

Every pack's `ontology.json` authors a 0-1 `importance` float + `concept_role` per concept, and
`classify_metric()` does use it (branch 3) — but there is no ordered sequence anywhere
("HR: Attrition > Retention > Engagement > Productivity > Payroll") beyond whatever the flat
score happens to produce, and `score_business_importance()`'s "cross-domain importance" factor is
a fixed, domain-neutral tuple (`revenue, profit, margin, retention`), not domain-specific ranking.

## Sanity gate — a real, live, pre-render gate exists (`governance_gate/`) and does more than expected

Contrary to a "no gate exists" assumption, `governance_gate/gate.py` is real, live, and runs on
every generation (`studio_session/orchestrator.py::_generate`). It already: prevents a
Structural/Technical headline while Business/Executive exists (via the same
`hierarchy_preferred_headline` gate, called earlier); rewrites a recommendation to an honest
"insufficient evidence" posture when `sufficient=False`; caps confidence PROSE to match the
decision's actual confidence label; and drops ≥100%-magnitude incoherent sentences. What it does
NOT do: block/rewrite a business-invalid causal relationship (detected and scored only, per
Ruleset 3's own "report, not rewrite" design), or catch a general ambiguous percentage (only the
narrow ≥100%-magnitude case).

## Full detail per concern

- `EXECUTIVE_KPI_SELECTION_AUDIT.md` — Tasks 1/2 full trace + the unification fix.
- `BUSINESS_CAUSALITY_AUDIT.md` — Tasks 3/4/5 full trace + the `kpi_dependency_graph` activation.
- `DRIVER_REASONING_REPORT.md`, `EXECUTIVE_SUMMARY_REPORT.md`, `PERCENTAGE_VALIDATION_REPORT.md`,
  `FORECAST_INTELLIGENCE_REPORT.md`, `DOMAIN_ANALYTICS_QUALITY_REPORT.md` — per-task detail plus
  before/after validation, written after implementation.
- `EXECUTIVE_INTELLIGENCE_V2_REPORT.md` — the master summary.
