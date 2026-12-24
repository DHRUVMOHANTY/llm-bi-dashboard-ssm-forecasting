# Module Ownership

Which module owns each selection decision, and where the same decision gets made more than once.

## Ownership table

| Selection | Owning module / function | Consumed by | Informed by evidence_coverage? | Informed by bundle? |
|---|---|---|---|---|
| Headline TEXT (`ca.metric`) | `studio_session/orchestrator.py::_build_canonical_analysis` → `_headline_from_ranking` → `executive_metric_intelligence.hierarchy_preferred_headline` | root_cause, narrative_authority (→ headline text on all 3 surfaces), EBRE, narrative grounding, decision_package | **Yes** (Production Integration) | Yes |
| KPI Tile row | `dashboard_intelligence/section_planner.py::plan_kpis` | Dashboard's executive KPI row | No — doesn't call the gate at all | No |
| Breakdown charts | `dashboard_intelligence/widget_planner.py::build_context` (`ctx.headline`) | Dashboard chart titles/yAxis; a KPI "is this the headline" annotation | No | No (bundle never passed) |
| Forecast candidate pool | `query_dashboard/forecast_enrich.py::select_forecast_measures` (calls `build_context` again, no adapter) | Which ≤4 metrics even get forecast-computed | No | No; also no adapter |
| `registry.lead_forecast_metric` | `intelligence_layer/figures.py::_lead_forecast_metric` | Forecast widget, top-level `forecast[]`; **and, via the fallback chain below, everything in decisionLayer** | No | No |
| `bundle.drivers` | `driver_engine/engine.py::build_drivers` (own `_lead_metric` fallback) | decisionLayer drivers | No (evidence_coverage exists later in the pipeline; not passed at this Phase-28 call site) | Reads `registry.lead_forecast_metric` first |
| `bundle.risks` | `risk_engine/engine.py::risks_from_bundle` (own `_lead_metric` fallback) | decisionLayer risks | No | Reads `registry.lead_forecast_metric` first |
| `bundle.recommendations_v2` | `recommendation_engine/engine.py::recommendations_from_bundle` (own `_lead_metric` fallback) | decisionLayer recommendations | No | Reads `registry.lead_forecast_metric` first |
| decisionLayer block (dashboard+memo+presentation) | `decision_layer/engine.py::decision_layer_block` (own, 4th `_lead_metric` fallback) — **no `metric` parameter exists** | `query_dashboard/builder.py`, `schema_assembler/memo_builder.py`, `schema_assembler/presentation_builder.py` (×2 call sites) | No | Reads `registry.lead_forecast_metric` first |
| Presentation forecast slide | `schema_assembler/presentation_builder.py::_build_forecast_slide` (direct read, bypasses decision_layer) | Presentation forecast slide | No | Reads `registry.lead_forecast_metric` directly |
| Decision Intelligence (`ca.decision_package`) | `decision_intelligence.build_decision_package` | Decision Intelligence surfaces | N/A (post-ranking) | **Receives `metric=ca.metric` explicitly — correct** |

## Duplicated decision logic

**Five separate `_lead_metric`-shaped fallback functions exist**, one each in `driver_engine/
engine.py`, `risk_engine/engine.py`, `recommendation_engine/engine.py`, `decision_layer/engine.py`,
and (implicitly, inline) `intelligence_layer/__init__.py`. They are not fully independent —
all five check `figures.lead_forecast_metric` FIRST and only diverge in their own further fallback
(drivers/risks lists, then ranking tier-1) when that's unavailable — so in practice they resolve to
the same value (`registry.lead_forecast_metric`, "Camp 2") almost every time. This is **duplicated
code implementing one shared fallback rule**, not five independently-reasoned decisions — worth
collapsing into one shared helper, but not a source of additional divergence beyond what Camp 2
already causes.

**Three separate, genuinely independent calls to `hierarchy_preferred_headline`** exist beyond the
canonical one: `dashboard_intelligence/widget_planner.py::build_context` (no bundle/evidence_coverage),
`query_dashboard/forecast_enrich.py::select_forecast_measures` (no bundle/evidence_coverage/adapter —
calls `build_context` a second time with even less context), and the canonical
`orchestrator.py::_headline_from_ranking` itself. These CAN produce genuinely different answers from
each other and from `ca.metric` (unlike the five `_lead_metric` fallbacks above, which are
duplicated code around the same value) — this is where LPG/CRM/Finance/Manufacturing's `registry.
lead_forecast_metric` divergence actually originates.

**One selection with zero relationship to the Executive Metric Hierarchy at all**: `dashboard_
intelligence/section_planner.py::plan_kpis`. It predates Phase 67A (the classifier/gate this whole
audit is about) and was never retrofitted to consult it — its own tier/`MetricRole` rules are a
parallel universe that happens to often agree with the hierarchy gate's output, not because they
consult it, but because both draw on similar underlying `metric_intelligence` importance signals.

## Dependency graph (text form)

```
metric_intelligence.build_metric_ranking (ranking.profiles: tier, importance_score, role)
        │
        ├─▶ executive_metric_intelligence.classify_metric / hierarchy_preferred_headline
        │     ├─▶ [canonical, evidence-aware] orchestrator._headline_from_ranking → ca.metric
        │     ├─▶ [no bundle/evidence_coverage] widget_planner.build_context → ctx.headline
        │     │        ├─▶ query_dashboard/builder.py: chart titles/yAxis
        │     │        └─▶ forecast_enrich.select_forecast_measures: forecast candidate pool
        │     └─▶ [no bundle/evidence_coverage/adapter, narrow pool] figures._lead_forecast_metric
        │              → registry.lead_forecast_metric ("Camp 2")
        │                   ├─▶ driver_engine._lead_metric        ─┐
        │                   ├─▶ risk_engine._lead_metric           ├─▶ bundle.{drivers,risks,recommendations_v2}
        │                   ├─▶ recommendation_engine._lead_metric ─┘        (Phase 28, before ca.metric exists)
        │                   ├─▶ decision_layer._lead_metric → decision_layer_block
        │                   │        ├─▶ query_dashboard/builder.py        (dashboard decisionLayer)
        │                   │        ├─▶ schema_assembler/memo_builder.py  (memo decisionLayer)
        │                   │        └─▶ schema_assembler/presentation_builder.py (×2, presentation decisionLayer)
        │                   └─▶ presentation_builder._build_forecast_slide (direct read)
        │
        └─▶ dashboard_intelligence.section_planner.plan_kpis  [NEVER consults this classifier]
                  └─▶ dashboard's KPI tile row
```
