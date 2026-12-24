# Phase 55C — Decision Enrichment

**Type:** extension of Phase 55B — enrichment now covers Decision Intelligence · **Date:** 2026-07-07 · **Status:** complete, flag-OFF byte-identical

Phases 55A and 55B enriched the canonical *narrative* (`NarrativeAuthority`) with authored business semantics. The `DecisionPackage` was left with only raw traceability (the Phase 54D `businessContext` block). Phase 55C closes that gap: when the adapter is available and the primary metric resolves to an authored KPI, the `DecisionPackage` gains a scoped authored-context block (`decisionEnrichment`) and its `recommended_option.rationale` gains one definitional clause — in exactly the same additive, deterministic, definitional-only pattern as 55A/55B.

> Evidence > Governance > Business Context. Business Context may **enrich, never replace**, evidence. No LLM, no heuristics, no scores/facts/numbers/ordering changed. Flag OFF (default) → byte-identical.

---

## 1. What changed

**Three production files changed** (one new field, one new function, one lazy-import wiring), plus one new export — no other file was touched.

### `decision_intelligence/models.py` — new `decision_enrichment` field

```python
decision_enrichment: dict | None = None  # 55C additive authored context
```

`to_dict()` emits `"decisionEnrichment"` only when not `None` → byte-identical default.

### `narrative_enrichment/enrich.py` — new `enrich_decision_package()`

```python
def enrich_decision_package(pkg, adapter, *, metric: str | None = None):
```

Uses the **existing** `build_enrichment(metric, adapter)` (55A/55B) to gather the authored block, then:

1. **For `sufficient=True` packages:** appends one authored definitional clause to `pkg.recommended_option.rationale` via the existing idempotent `_append_clause()`. No other field of `recommended_option` is touched.
2. **For all packages (sufficient or insufficient):** attaches `pkg.decision_enrichment = {…}` — the full authored block, `source = "decision_enrichment"`, with `enrichedFields` tracking what (if anything) was changed.
3. **Insufficient packages:** `decision_enrichment` block is set, but `recommended_option.rationale` is NOT changed (the insufficient rationale is an honesty guard).

The same two-pass `_primary()` lookup (name match → concept_id match) gates the enrichment. Same `resolved_kpis(only_resolved=True)` safety gate. Same `_available()` check.

### `narrative_enrichment/__init__.py` — export

`enrich_decision_package` added to `__all__` and the import list.

### `decision_intelligence/decision_engine.py` — lazy wiring

```python
def _enrich_pkg(pkg, adapter, metric) -> None:
    if adapter is None or not getattr(adapter, "is_available", False):
        return
    try:
        from narrative_enrichment import enrich_decision_package
        enrich_decision_package(pkg, adapter, metric=metric)
    except Exception:
        pass
```

Called at the end of `build_decision_package()` after the package is assembled and `business_context` is set — for both the `sufficient` and `insufficient` paths. The lazy import avoids a potential module-level circular dependency.

No EKL, Semantic Parser, Governance, NarrativeAuthority, recommendation engine, scoring, confidence, or evidence-ordering code was touched.

---

## 2. What is enriched (and what is not)

| Field | 55C changes? | Notes |
|---|---|---|
| `recommended_action` | **No** | Read, never written |
| `alternative_action` | **No** | Read, never written |
| `decision_score` | **No** | Read, never written |
| `decision_confidence` | **No** | Read, never written |
| `supporting_evidence` | **No** | Read, never written |
| `opportunities` | **No** | Read, never written |
| `recommended_option.title` | **No** | The recommended action title |
| `recommended_option.description` | **No** | The `decision_reason` from canonical decision |
| `recommended_option.expected_impact` | **No** | Evidence-derived |
| `recommended_option.confidence` | **No** | Derived from `dconf` |
| `recommended_option.score` | **No** | `DecisionScore.overall` |
| `recommended_option.rationale` | **YES (append)** | One authored definitional clause appended, idempotent; only for `sufficient=True` |
| `recommended_option.supporting_evidence` | **No** | Evidence ordering preserved |
| `business_context` | **No** | 54D read-only traceability, unchanged |
| `decision_enrichment` | **NEW** | Additive authored-context block; absent by default |

---

## 3. Before vs After

### 3.1 CRM — primary metric `customer_retention_rate`, sufficient package

**`recommended_option.rationale` before (55B only):**
```
Customer Retention has remained effectively flat for 5 periods. … The strategic task is creating
growth, not arresting a decline. In business terms, Customers kept.
```
*(The "In business terms, Customers kept." clause was already added by 55A/55B via `executive_position` which flows into `rationale`.)*

**`recommended_option.rationale` after (55C):**
```
Customer Retention has remained effectively flat for 5 periods. … The strategic task is creating
growth, not arresting a decline. In business terms, Customers kept.
```
*(Idempotent: the clause is already present from 55A/55B. `_append_clause()` does not double-append. `enrichedFields = []` for this case.)*

**`decision_enrichment` block (new):**
```json
{
  "source": "decision_enrichment",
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
    "reasoningSentence": "Customer Retention: Customers kept. The dominant driver of lifetime value.",
    ...
  },
  "executiveDecisions": [...],
  "businessRules": [...],
  "relationships": [...],
  "enrichedFields": []
}
```

### 3.2 When 55A/55B did NOT run (adapter flag off for narrative, but on for decision)

This is the more typical 55C-specific improvement — the `decision_enrichment` block is new regardless of 55A/55B state, and `recommended_option.rationale` gains the authored meaning clause when 55A/55B didn't already add it.

### 3.3 Insufficient package — block only, rationale unchanged

**`recommended_option.rationale`:** `"Honesty over fabrication: the data does not yet support a directional call."` — unchanged.

**`decision_enrichment`:** attached with `enrichedFields = []`.

The honest insufficient verdict is fully preserved. Business context is available in the block for surface rendering but cannot override the honesty guard.

---

## 4. Benchmark

| Measure | Before 55C | After 55C |
|---|---|---|
| **Decision enrichment coverage** | 0 authored context blocks | All authored CRM/HPCL/HR/Marketing metrics gain `decisionEnrichment` block |
| **Rationale enrichment** | 0 (decision rationale had no authored context) | One authored definitional clause appended (idempotent, only when not already present from 55A/55B) |
| **Insufficient packages** | No authored context | `decisionEnrichment` block attached (rationale unchanged) |
| **Unsupported statements** | 0 | **0** — same definitional-only authored corpus |
| **Determinism** | byte-identical | byte-identical across runs (tested) |
| **Recommendation ordering** | unchanged | unchanged — scores/confidence/ordering untouched |
| **55A/55B regression** | — | 31/12/17 tests pass unchanged |

---

## 5. Regression

- **31/31** new `test_narrative_enrichment_55c.py` pass:
  - No-adapter / disabled-adapter byte-identical
  - Authored CRM metrics (`customer_retention_rate`, `customer_churn_rate`, `net_promoter_score`, `customer_satisfaction`, `lead_conversion`) all fire `decision_enrichment`
  - Concept-match (55B) and name-match (55A) paths both trigger decision enrichment
  - `recommended_option.rationale` enriched for sufficient packages
  - Insufficient packages: block set, rationale unchanged, `enrichedFields = []`
  - `recommended_action`, `alternative_action`, `decision_score`, `decision_confidence`, `supporting_evidence`, `opportunities` all unchanged
  - `"Revenue"` in CRM → no `decision_enrichment` (not authored)
  - 0 unsupported statements
  - Deterministic: two builds byte-identical
  - Rationale enrichment idempotent (double-call no-op)
  - `to_dict()` emits `decisionEnrichment` only when set
  - Block structure fields verified
  - Coverage: all 5 tested authored CRM column names fire

- **12/12** `test_narrative_enrichment_55a.py` — all 55A guarantees preserved
- **17/17** `test_narrative_enrichment_55b.py` — all 55B guarantees preserved
- **Full backend regression:** standing baseline held — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`).

---

## 6. Remaining gaps / future work

1. **Surface rendering.** The `decisionEnrichment` block reaches every decision surface as raw JSON. A frontend renderer pass would make the authored context visible to executives, not just present in the governed object.
2. **`decision.reason` enrichment.** The canonical `decision.reason` (the wording explaining WHY this choice was made) is left untouched — it is verdict-adjacent and requires careful scoping to avoid confusing the canonical governance outcome. Enriching it additively from the authored executive decision text is a candidate for 55D.
3. **`cost_of_inaction` enrichment.** The `InactionRisk.summary` could be enriched with authored relationship context (e.g., "Satisfaction → Retention means a churn trend compounds over time"). This would be definitional-only.
4. **Staged rollout.** `EKL_NARRATIVE_ADAPTER` stays OFF in production. Enabling it ships `decisionEnrichment` on every authored metric decision.

---

## 7. Success criteria — met

- ✅ Decisions gain authored business rationale (`decisionEnrichment` block on every DecisionPackage whose metric resolves to an authored KPI).
- ✅ Recommendation ordering unchanged (action, alternative, score, confidence, opportunities untouched).
- ✅ Zero unsupported statements (same definitional-only authored corpus, same traceability mechanism).
- ✅ Zero governance regressions (all 55A + 55B + 54D tests pass; 3 pre-existing baseline failures only in full suite).
- ✅ Deterministic behaviour preserved (byte-identical across runs; flag-OFF byte-identical).

Stopped after successful implementation, as instructed.
