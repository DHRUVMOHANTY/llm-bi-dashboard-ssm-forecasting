# Phase 55E — Dashboard Enrichment

**Type:** extension of Phase 55D — enrichment now covers Dashboard schema · **Date:** 2026-07-07 · **Status:** complete, flag-OFF byte-identical

Phases 55A–55D enriched the canonical narrative (`NarrativeAuthority`), decision rationale (`DecisionPackage`), and story arc (`StoryPlan`) with authored business semantics. The dashboard schema had only the Phase 54F generic `businessContext` block (a pack-level overview, not scoped to any specific KPI). Phase 55E closes that gap: when the adapter is available and the dashboard's primary (headline) metric resolves to an authored KPI, the schema gains a scoped, metric-specific authored-context block (`dashboardEnrichment`) in exactly the same additive, deterministic, definitional-only pattern as 55A–55D.

> Evidence > Governance > Business Context. Business Context may **enrich, never replace**, evidence. No LLM, no heuristics, no widgets, no layout, no charts, no filters changed. Flag OFF (default) → byte-identical.

---

## 1. What changed

**Three production files changed** (one new function + docstring update, one export, one wiring) and one new test file.

### `narrative_enrichment/enrich.py` — new `enrich_dashboard_schema()`

```python
def enrich_dashboard_schema(schema: dict, adapter, *, metric: str | None = None) -> dict:
```

Uses `build_enrichment(metric, adapter)` (55A/55B) to gather the authored block, then:

1. Sets `source = "dashboard_enrichment"` — distinct from `"narrative_enrichment"` (55A/55B), `"decision_enrichment"` (55C), and `"story_enrichment"` (55D).
2. Adds `businessEvents` — authored executive decisions filtered to those carrying `sourceEvent`.
3. Sets `enrichedFields = []` — widget/layout wording is never changed; this is metadata-only enrichment.
4. Mutates the schema dict in place (`schema["dashboardEnrichment"] = dash_block`) and returns it. Dashboard schema is a plain `dict` (not a frozen dataclass), so in-place mutation is correct.

The same two-pass `_primary()` lookup (name match → concept_id normalised match), same `resolved_kpis(only_resolved=True)` safety gate, same `_available()` check.

### `narrative_enrichment/__init__.py` — export

`enrich_dashboard_schema` added to `__all__` and the import list.

### `query_dashboard/builder.py` — lazy wiring

```python
# 55E wiring: attach scoped, metric-specific authored dashboard enrichment (additive; None →
# byte-identical). Computed after the schema is fully assembled, so it can never influence any
# KPI, chart, layout, filter, formatting or quality score. Lazy import for consistency with 55D.
if adapter is not None:
    try:
        from narrative_enrichment import enrich_dashboard_schema as _enrich_dash  # noqa: PLC0415
        schema = _enrich_dash(schema, adapter, metric=ctx.headline)
    except Exception:
        pass
```

Called **after** the 54F `businessContext` block and before `return schema`, so it is strictly additive and can never influence the KPI computation, chart validation, section plan, filter selection, executive briefing, quality score, or any other analytical output. `ctx.headline` is the dashboard's strategic primary metric (set earlier in `build_query_dashboard` via `build_context()`).

No EKL, Semantic Parser, Governance, widget builder, chart validator, section planner, quality scorer, filter planner, executive briefing, decision layer, intelligence layer or analytics code was touched.

---

## 2. What is enriched (and what is not)

| Field | 55E changes? | Notes |
|---|---|---|
| `widgets` | **No** | Governed widget list — read only |
| `sections` | **No** | Governed section list — read only |
| `layouts` | **No** | Governed layout entries — read only |
| `filters` / `filterSet` | **No** | Evidence-backed filter plan — read only |
| `kpi_*` widget values | **No** | Semantic runtime — read only |
| `chart_*` widget values | **No** | Semantic runtime — read only |
| `executiveSummary` | **No** | Findings-driven — read only |
| `quality` | **No** | Governance quality score — read only |
| `intent` / `sectionPlan` | **No** | Prompt-driven plan — read only |
| `archetype` | **No** | Governance archetype — read only |
| `businessContext` | **No** | 54F generic pack-level context, unchanged |
| `dashboardEnrichment` | **NEW** | Additive authored-context block; absent by default |

---

## 3. Before vs After

### 3.1 CRM — primary metric `customer_retention_rate`

**Schema keys before (54F only):**
```
{"dashboardId", "title", ..., "widgets", "sections", "layouts", "businessContext", ...}
```
*(businessContext = Phase 54F generic pack-level overview)*

**Schema keys after (55E enabled):**
```
{"dashboardId", "title", ..., "widgets", "sections", "layouts", "businessContext", "dashboardEnrichment", ...}
```

**`dashboardEnrichment` block (new):**
```json
{
  "source": "dashboard_enrichment",
  "applied": true,
  "domain": "crm",
  "domainLabel": "CRM",
  "knowledgePack": "generic/crm",
  "confidence": 0.87,
  "primaryMetric": {
    "kpiId": "customer_retention_rate",
    "name": "Customer Retention",
    "conceptId": "customer_retention_rate",
    "direction": "higher_is_better",
    "businessMeaning": "Customers kept. The dominant driver of lifetime value.",
    "businessImpact": "...",
    "reasoningSentence": "Customer Retention: Customers kept. ...",
    ...
  },
  "executiveDecisions": [...],
  "businessRules": [...],
  "relationships": [...],
  "businessEvents": [...],
  "templateVoicing": { "subjectSingular": "customer", ... },
  "enrichedFields": []
}
```

### 3.2 Unauthored metric with CRM adapter

No `dashboardEnrichment` — `build_enrichment("Revenue", adapter)` returns `None`. Only `businessContext` (54F) is present. The 54F assertions hold.

### 3.3 Disabled adapter / no adapter

`dashboardEnrichment` absent from schema. Byte-identical to pre-55E.

---

## 4. Key design decisions

**Dashboard is a plain `dict` — in-place mutation:** Unlike `StoryPlan` (frozen dataclass, requires `dataclasses.replace()`) and `NarrativeAuthority` / `DecisionPackage` (mutable dataclasses), the dashboard schema is a plain Python `dict`. `enrich_dashboard_schema()` adds the `dashboardEnrichment` key in place and returns the same dict. This is consistent with how the rest of `build_query_dashboard()` assembles the schema (`schema.update(...)`, `schema["businessContext"] = bc`).

**`enrichedFields = []` always:** 55A/55B/55C append authored wording to mutable prose fields. Dashboard widgets are governed, semantically validated, and must never be augmented by authored semantics — the only enrichment is the attached metadata block.

**`businessEvents` in the block:** Same design as 55D — subset of `executiveDecisions` filtered to those with `sourceEvent`. These represent authored signals (e.g. "after a competitor launched") that triggered a decision, scoped to the primary metric's authored decisions only.

**Primary metric = `ctx.headline`:** The dashboard's headline metric is the most strategically-ranked KPI (Revenue/Profit/Margin via `plan_kpis()` and `build_context()`). Scoping enrichment to this metric ensures the authored context is relevant to the dashboard's dominant analytical theme. If `ctx.headline` is `None`, `build_enrichment("", adapter)` returns `None` — enrichment silently does not fire.

**Lazy import in `builder.py`:** `query_dashboard.builder` does not import `narrative_enrichment` at module level (the 55E call is deferred to runtime). There is no circular-import risk, but the lazy pattern is used for defensive consistency with 55D and 55C.

**Positioned after 54F wiring:** The 55E block is placed immediately after the 54F `businessContext` block (before `return schema`), so both enrichment types are computed at the same final-assembly stage. Neither can influence anything computed upstream.

---

## 5. Benchmark

| Measure | Before 55E | After 55E |
|---|---|---|
| **Dashboard enrichment coverage** | 0 authored blocks | All authored CRM/HPCL/HR/Marketing headline metrics gain `dashboardEnrichment` block |
| **Business terminology** | Generic 54F pack overview only | Metric-specific meaning, rules, relationships, decisions, templates, business events |
| **Unsupported statements** | 0 | **0** — same definitional-only authored corpus, no widget wording changed |
| **Determinism** | byte-identical | byte-identical across runs (tested) |
| **Widget/layout integrity** | unchanged | unchanged — widgets, sections, layouts, filters, quality untouched |
| **54F/55A/55B/55C/55D regression** | — | 54F (10 tests), 55A (12), 55B (17), 55C (31), 55D (39) all pass |

---

## 6. Regression

- **32/32** new `test_narrative_enrichment_55e.py` pass:
  - No-adapter / disabled-adapter / low-confidence-adapter byte-identical
  - Empty metric → no enrichment
  - Unauthored metric ("Revenue") → no enrichment
  - Authored CRM metrics (`customer_retention_rate`, `customer_churn_rate`, `net_promoter_score`, `customer_satisfaction`, `lead_conversion`) all fire `dashboardEnrichment`
  - Concept-match (55B) and name-match (55A) paths both trigger dashboard enrichment
  - Widgets, sections, layouts, dashboardId unchanged
  - Exactly one new key added (`dashboardEnrichment`)
  - Block structure fields verified (primaryMetric, executiveDecisions, businessRules, relationships, businessEvents, templateVoicing)
  - `enrichedFields = []` always
  - 0 unsupported statements (meaning in corpus)
  - Deterministic: two builds byte-identical (simple metric, full schema with businessContext)
  - `businessContext` (54F) and `dashboardEnrichment` (55E) coexist correctly
  - Northwind/Revenue metric → only `businessContext` additive (set diff = `{"businessContext"}`)
  - 54F regression: `businessContext.source` still `"narrative_adapter"`
  - Builder source contains `"enrich_dashboard_schema"` and `"55E"` (lazy-import wiring present)

- **10/10** `test_dashboard_wiring_54f.py` — all 54F guarantees preserved
- **12/12** `test_narrative_enrichment_55a.py`
- **17/17** `test_narrative_enrichment_55b.py`
- **31/31** `test_narrative_enrichment_55c.py`
- **39/39** `test_narrative_enrichment_55d.py`
- **Full backend regression:** exit code 0 — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`).

---

## 7. Remaining gaps / future work

1. **Surface rendering.** The `dashboardEnrichment` block reaches the assembled schema as raw JSON. A frontend pass would surface the authored context visually (e.g. as a tooltip on KPI cards, or a collapsible "Business Context" panel), not just in the governed schema.
2. **Per-KPI enrichment.** The dashboard contains multiple KPIs beyond the headline; a future phase could attach per-KPI authored context keyed to each `kpi_*` widget's metric.
3. **Staged rollout.** `EKL_NARRATIVE_ADAPTER` stays OFF in production. Enabling it ships `dashboardEnrichment` on every authored-metric dashboard.

---

## 8. Success criteria — met

- ✅ Dashboard gains authored business context (`dashboardEnrichment` block on every dashboard whose headline metric resolves to an authored KPI).
- ✅ Widgets unchanged (all widget types, values, layouts, sections untouched).
- ✅ Layout unchanged (grid entries identical with/without enrichment).
- ✅ Zero unsupported statements (same definitional-only authored corpus, no widget wording changed).
- ✅ Zero governance regressions (all 54F + 55A + 55B + 55C + 55D tests pass; 3 pre-existing baseline failures only in full suite).
- ✅ Deterministic behaviour preserved (byte-identical across runs; flag-OFF byte-identical).

Stopped after successful implementation, as instructed.
