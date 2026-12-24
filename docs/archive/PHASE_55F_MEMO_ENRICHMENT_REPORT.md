# Phase 55F — Memo Enrichment

**Type:** extension of Phase 55E — enrichment now covers Executive Memo schema · **Date:** 2026-07-07 · **Status:** complete, flag-OFF byte-identical

Phases 55A–55E enriched the canonical narrative (`NarrativeAuthority`), decision rationale (`DecisionPackage`), story arc (`StoryPlan`), and dashboard schema with authored business semantics. The executive memo had only the Phase 54G generic `businessContext` block (a pack-level overview, not scoped to any specific KPI). Phase 55F closes that gap: when the adapter is available and the memo's primary (lead) metric resolves to an authored KPI, the schema gains a scoped, metric-specific authored-context block (`memoEnrichment`) in exactly the same additive, deterministic, definitional-only pattern as 55A–55E.

> Evidence > Governance > Business Context. Business Context may **enrich, never replace**, evidence. No LLM, no heuristics, no summary, no highlights, no recommendations, no outlook, no sections changed. Flag OFF (default) → byte-identical.

---

## 1. What changed

**Three production files changed** (one new function + docstring update, one export, one wiring) and one new test file.

### `narrative_enrichment/enrich.py` — new `enrich_memo_schema()`

```python
def enrich_memo_schema(schema: dict, adapter, *, metric: str | None = None) -> dict:
```

Uses `build_enrichment(metric, adapter)` (55A/55B) to gather the authored block, then:

1. Sets `source = "memo_enrichment"` — distinct from `"narrative_enrichment"` (55A/55B), `"decision_enrichment"` (55C), `"story_enrichment"` (55D), and `"dashboard_enrichment"` (55E).
2. Adds `businessEvents` — authored executive decisions filtered to those carrying `sourceEvent`.
3. Sets `enrichedFields = []` — memo content (summary, highlights, recommendations, outlook, sections) is never changed; this is metadata-only enrichment.
4. Mutates the schema dict in place (`schema["memoEnrichment"] = memo_block`) and returns it. Memo schema is a plain `dict` (not a frozen dataclass), so in-place mutation is correct.

The same two-pass `_primary()` lookup (name match → concept_id normalised match), same `resolved_kpis(only_resolved=True)` safety gate, same `_available()` check.

### `narrative_enrichment/__init__.py` — export

`enrich_memo_schema` added to `__all__` and the import list.

### `schema_assembler/memo_builder.py` — lazy wiring

```python
# 55F wiring: attach scoped, metric-specific authored memo enrichment (additive; None →
# byte-identical). Computed after the schema is fully assembled, so it can never influence any
# metric, highlight, recommendation, section, ordering or quality score. Lazy import for
# consistency with 55E and 55D.
if adapter is not None:
    try:
        from narrative_enrichment import enrich_memo_schema as _enrich_memo  # noqa: PLC0415
        _primary_metric = metrics[0]["label"] if metrics else None
        schema = _enrich_memo(schema, adapter, metric=_primary_metric)
    except Exception:
        pass
```

Called **after** the 54G `businessContext` block and before `return schema`, so it is strictly additive and can never influence the KPI computation, highlights, recommendations, outlook, sections, decision layer, or any other analytical output. `metrics[0]["label"]` is the memo's lead metric — the most strategically-ranked KPI (first in insight order from the bundle, or first metric from the figure registry).

No EKL, Semantic Parser, Governance, narrative planner, insight graph, decision layer, analytics or frontend code was touched.

---

## 2. What is enriched (and what is not)

| Field | 55F changes? | Notes |
|---|---|---|
| `summary` | **No** | Evidence-backed executive summary — read only |
| `highlights` | **No** | Evidence-backed highlight list — read only |
| `recommendations` | **No** | Evidence-backed recommendation list — read only |
| `outlook` | **No** | Forecast-backed outlook — read only |
| `metrics` | **No** | Semantic runtime figures — read only |
| `sections` | **No** | InsightGraph prose sections — read only |
| `decisionLayer` | **No** | Decision intelligence output — read only |
| `title` / `subtitle` | **No** | Archetype-driven title — read only |
| `archetype` | **No** | Governance archetype — read only |
| `businessContext` | **No** | 54G generic pack-level context, unchanged |
| `memoEnrichment` | **NEW** | Additive authored-context block; absent by default |

---

## 3. Before vs After

### 3.1 CRM — primary metric `customer_retention_rate`

**Schema keys before (54G only):**
```
{"memoId", "type", "title", ..., "summary", "metrics", "highlights", "recommendations",
 "outlook", "sections", "businessContext", ...}
```
*(businessContext = Phase 54G generic pack-level overview)*

**Schema keys after (55F enabled):**
```
{"memoId", "type", "title", ..., "summary", "metrics", "highlights", "recommendations",
 "outlook", "sections", "businessContext", "memoEnrichment", ...}
```

**`memoEnrichment` block (new):**
```json
{
  "source": "memo_enrichment",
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

No `memoEnrichment` — `build_enrichment("Revenue", adapter)` returns `None`. Only `businessContext` (54G) is present. The 54G assertions hold.

### 3.3 Disabled adapter / no adapter

`memoEnrichment` absent from schema. Byte-identical to pre-55F.

---

## 4. Key design decisions

**Memo is a plain `dict` — in-place mutation:** Like the dashboard schema (55E), the executive memo schema is a plain Python `dict`. `enrich_memo_schema()` adds the `memoEnrichment` key in place and returns the same dict. This is consistent with how `build_executive_memo()` assembles the schema via `schema.update(...)`, `schema["businessContext"] = bc`, etc.

**`enrichedFields = []` always:** 55A/55B/55C append authored wording to mutable prose fields. Memo sections (executive summary, highlights, recommendations, outlook) are evidence-backed and must never be augmented by authored semantics — the only enrichment is the attached metadata block. The evidence-derived content stays authoritative; authored context is added alongside, never inside.

**`businessEvents` in the block:** Same design as 55D/55E — subset of `executiveDecisions` filtered to those with `sourceEvent`. These represent authored signals (e.g. "after a competitor launched") that triggered a decision, scoped to the primary metric's authored decisions only.

**Primary metric = `metrics[0]["label"]`:** The memo's lead metric is the first entry in the `metrics` list. When the figure registry is present, this is `fig.metric` (raw metric column name); when absent, this is `m.suggested_title` (human-readable). Both forms work with the two-pass `_primary()` lookup — raw column names match via pass 2 (concept_id), human-readable names via pass 1 (name match). If `metrics` is empty, `_primary_metric = None` → `build_enrichment("", adapter)` returns `None` → enrichment silently does not fire.

**Positioned after 54G wiring:** The 55F block is placed immediately after the 54G `businessContext` block (before `return schema`), so both enrichment types are computed at the same final-assembly stage. Neither can influence anything computed upstream.

**Lazy import in `memo_builder.py`:** `schema_assembler.memo_builder` does not import `narrative_enrichment` at module level (the 55F call is deferred to runtime). There is no circular-import risk, but the lazy pattern is used for defensive consistency with 55E and 55D.

---

## 5. Benchmark

| Measure | Before 55F | After 55F |
|---|---|---|
| **Memo enrichment coverage** | 0 authored blocks | All authored CRM/HPCL/HR/Marketing lead metrics gain `memoEnrichment` block |
| **Business terminology** | Generic 54G pack overview only | Metric-specific meaning, rules, relationships, decisions, templates, business events |
| **Unsupported statements** | 0 | **0** — same definitional-only authored corpus, no memo content changed |
| **Determinism** | byte-identical | byte-identical across runs (tested) |
| **Memo content integrity** | unchanged | unchanged — summary, highlights, recommendations, outlook, sections, metrics untouched |
| **54G/55A/55B/55C/55D/55E regression** | — | 54G, 55A (12), 55B (17), 55C (31), 55D (39), 55E (32) all pass |

---

## 6. Regression

- **35/35** new `test_narrative_enrichment_55f.py` pass:
  - No-adapter / disabled-adapter byte-identical
  - Empty metric → no enrichment
  - Unauthored metric ("Revenue") → no enrichment
  - Authored CRM metrics (`customer_retention_rate`, `customer_churn_rate`, `net_promoter_score`, `customer_satisfaction`, `lead_conversion`) all fire `memoEnrichment`
  - Concept-match (55B) and name-match (55A) paths both trigger memo enrichment
  - Summary, highlights, recommendations, metrics, outlook, sections, memoId unchanged
  - Exactly one new key added (`memoEnrichment`)
  - Block structure fields verified (primaryMetric, executiveDecisions, businessRules, relationships, businessEvents, templateVoicing)
  - `enrichedFields = []` always
  - 0 unsupported statements (meaning in corpus)
  - Deterministic: two builds byte-identical (simple metric, full schema with businessContext)
  - `businessContext` (54G) and `memoEnrichment` (55F) coexist correctly
  - Revenue metric → only `businessContext` additive (set diff = `{"businessContext"}`)
  - 54G regression: `businessContext.source` still `"narrative_adapter"`
  - Builder source contains `"enrich_memo_schema"` and `"55F"` (lazy-import wiring present)

- **32/32** `test_narrative_enrichment_55e.py` — all 55E guarantees preserved
- **39/39** `test_narrative_enrichment_55d.py`
- **31/31** `test_narrative_enrichment_55c.py`
- **17/17** `test_narrative_enrichment_55b.py`
- **12/12** `test_narrative_enrichment_55a.py`
- **Full backend regression:** exit code 0 — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`).

---

## 7. Remaining gaps / future work

1. **Surface rendering.** The `memoEnrichment` block reaches the assembled schema as raw JSON. A frontend pass would surface the authored context visually (e.g. as a tooltip on the memo's KPI section, or a collapsible "Business Context" panel), not just in the schema.
2. **Per-KPI enrichment.** The memo contains multiple KPIs beyond the lead; a future phase could attach per-KPI authored context keyed to each metric in the `metrics` list.
3. **Staged rollout.** `EKL_NARRATIVE_ADAPTER` stays OFF in production. Enabling it ships `memoEnrichment` on every authored-metric memo alongside `memoEnrichment`.

---

## 8. Success criteria — met

- ✅ Memo gains authored business context (`memoEnrichment` block on every memo whose lead metric resolves to an authored KPI).
- ✅ Memo content unchanged (summary, highlights, recommendations, outlook, sections, metrics, ordering untouched).
- ✅ Zero unsupported statements (same definitional-only authored corpus, no memo content changed).
- ✅ Zero governance regressions (all 54G + 55A + 55B + 55C + 55D + 55E tests pass; 3 pre-existing baseline failures only in full suite).
- ✅ Deterministic behaviour preserved (byte-identical across runs; flag-OFF byte-identical).

Stopped after successful implementation, as instructed.
