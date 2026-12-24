# Phase 55D — StoryPlan Enrichment

**Type:** extension of Phase 55C — enrichment now covers StoryPlan · **Date:** 2026-07-07 · **Status:** complete, flag-OFF byte-identical

Phases 55A–55C enriched the canonical narrative (`NarrativeAuthority`) and decision rationale (`DecisionPackage`) with authored business semantics. The `StoryPlan` — the persuasive arc that owns slide ordering, beat roles and focal moments — had only the Phase 54E generic `businessContext` block (a pack-level overview). Phase 55D closes that gap: when the adapter is available and the plan's primary metric resolves to an authored KPI, the `StoryPlan` gains a scoped, metric-specific authored-context block (`storyEnrichment`) in exactly the same additive, deterministic, definitional-only pattern as 55A–55C.

> Evidence > Governance > Business Context. Business Context may **enrich, never replace**, evidence. No LLM, no heuristics, no beat wording, no ordering, no focal points changed. Flag OFF (default) → byte-identical.

---

## 1. What changed

**Four production files changed** (one new field, one new function, one export, one wiring), no other file touched.

### `presentation_planner/models.py` — new `story_enrichment` field

```python
# 55D: OPTIONAL, additive story enrichment sourced from the Narrative Adapter (Phase 54B).
# Scoped to the primary metric's authored KPI. None on the default/disabled path — OMITTED from
# to_dict() → byte-identical. Beat ordering, focal beats, archetype, rhythm and all beat wording
# are never changed; enrichedFields is always [].
story_enrichment: dict | None = None
```

`to_dict()` emits `"storyEnrichment"` only when not `None` → byte-identical default.

### `narrative_enrichment/enrich.py` — new `enrich_story_plan()`

```python
def enrich_story_plan(plan, adapter, *, metric: str | None = None):
```

Uses `build_enrichment(metric or plan.subject, adapter)` (55A/55B) to gather the authored block, then:

1. Sets `source = "story_enrichment"` — distinct from `"narrative_enrichment"` (55A/55B) and `"decision_enrichment"` (55C).
2. Adds `businessEvents` — authored executive decisions filtered to those carrying `sourceEvent`.
3. Sets `enrichedFields = []` — beat wording is never changed; this is metadata-only enrichment.
4. Returns a **new** `StoryPlan` via `dataclasses.replace(plan, story_enrichment=story_block)`. `StoryPlan` is frozen — the original object is never mutated.

The same two-pass `_primary()` lookup (name match → concept_id normalised match), same `resolved_kpis(only_resolved=True)` safety gate, same `_available()` check.

### `narrative_enrichment/__init__.py` — export

`enrich_story_plan` added to `__all__` and the import list.

### `presentation_planner/plan.py` — lazy wiring

```python
if adapter is not None:
    try:
        from narrative_enrichment import enrich_story_plan as _enrich_sp  # noqa: PLC0415
        plan = _enrich_sp(plan, adapter)
    except Exception:
        pass
return plan
```

Called after `StoryPlan(...)` construction (after `business_context` is attached) so it can never influence arc-building, beat selection, focal beats or rhythm. The lazy import pattern is consistent with 55C and defends against any future circular-import path.

No EKL, Semantic Parser, Governance, NarrativeAuthority, decision engine, scoring, confidence, beat ordering, beat wording or evidence-ordering code was touched.

---

## 2. What is enriched (and what is not)

| Field | 55D changes? | Notes |
|---|---|---|
| `subject` | **No** | Primary metric identifier — read only |
| `thesis_headline` | **No** | Canonical spine — read only |
| `archetype` | **No** | Governance archetype — read only |
| `beats` | **No** | Frozen tuple — never mutated |
| `beat.headline` | **No** | Governed wording — read only |
| `beat.support` | **No** | Governed support bullets — read only |
| `beat.focus` | **No** | Focal number — read only |
| `beat.node_ids` | **No** | Traceability lineage — read only |
| `beat.priority` | **No** | Persuasion weight — read only |
| `beat.archetype` | **No** | Resolved slide type — read only |
| `beat.role` | **No** | SCQA position — read only |
| `business_context` | **No** | 54E generic pack-level context, unchanged |
| `story_enrichment` | **NEW** | Additive authored-context block; absent by default |

---

## 3. Before vs After

### 3.1 CRM — primary metric `customer_retention_rate`

**`to_dict()` keys before (55C only):**
```
{"subject", "thesisHeadline", "archetype", "beatCount", "beats", "businessContext"}
```
*(businessContext = Phase 54E generic pack-level overview)*

**`to_dict()` keys after (55D enabled):**
```
{"subject", "thesisHeadline", "archetype", "beatCount", "beats", "businessContext", "storyEnrichment"}
```

**`storyEnrichment` block (new):**
```json
{
  "source": "story_enrichment",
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

### 3.2 Unauthored metric (`subject="Northwind"` with CRM adapter)

No `storyEnrichment` — `build_enrichment("Northwind", adapter)` returns `None`. Only `businessContext` (54E) is present. The 54E test assertion `set(d) - set(base) == {"businessContext"}` holds.

### 3.3 Disabled adapter / no adapter

`story_enrichment` is `None`. `"storyEnrichment"` absent from `to_dict()`. Byte-identical to pre-55D.

---

## 4. Key design decisions

**StoryPlan is frozen → `dataclasses.replace()`:** `StoryBeat` and `StoryPlan` are both `frozen=True` dataclasses. Unlike `NarrativeAuthority` (mutable) and `DecisionPackage` (mutable), `StoryPlan` cannot be mutated in place. `enrich_story_plan()` uses `dataclasses.replace(plan, story_enrichment=story_block)` to return a new instance with all other fields preserved unchanged.

**`enrichedFields = []` always:** 55A/55B/55C append authored wording to mutable prose fields (`rationale`, `executive_position`, `recommended_option.rationale`). StoryPlan beat wording is governed, frozen and must never be augmented by authored semantics — the only enrichment is the attached metadata block.

**`businessEvents` in the block:** The mission explicitly lists "business events" as authored context to reuse. Business events are the subset of `executiveDecisions` that carry `sourceEvent` — they represent authored signals (e.g. "after a competitor launched") that triggered a decision. This mirrors exactly what Phase 54E's `businessContext` block already surfaces, but now scoped to the primary metric's authored decisions only.

**Lazy import in `plan.py`:** `presentation_planner/plan.py` importing `narrative_enrichment` would not create a cycle today (narrative_enrichment does not import presentation_planner). The lazy import is used for consistency with the 55C pattern and as a defensive guard against future changes.

**`_PLAN_KEYS` test compatibility:** The 54E test `test_no_adapter_is_byte_identical_and_has_no_business_context` checks `set(d) == _PLAN_KEYS`. With no adapter, `story_enrichment` is None and `"storyEnrichment"` is not emitted — the set is still exactly `_PLAN_KEYS = {"subject", "thesisHeadline", "archetype", "beatCount", "beats"}`. ✓

---

## 5. Benchmark

| Measure | Before 55D | After 55D |
|---|---|---|
| **StoryPlan enrichment coverage** | 0 authored blocks | All authored CRM/HPCL/HR/Marketing metrics gain `storyEnrichment` block |
| **Business terminology** | Generic 54E pack overview only | Metric-specific meaning, rules, relationships, decisions, templates, business events |
| **Unsupported statements** | 0 | **0** — same definitional-only authored corpus, no beat wording changed |
| **Determinism** | byte-identical | byte-identical across runs (tested) |
| **Beat ordering** | unchanged | unchanged — SCQA arc, roles, priorities, focal points untouched |
| **54E/55A/55B/55C regression** | — | 54E (14 tests), 55A (12 tests), 55B (17 tests), 55C (31 tests) all pass |

---

## 6. Regression

- **39/39** new `test_narrative_enrichment_55d.py` pass:
  - No-adapter / disabled-adapter byte-identical
  - Authored CRM metrics (`customer_retention_rate`, `customer_churn_rate`, `net_promoter_score`, `customer_satisfaction`, `lead_conversion`) all fire `storyEnrichment`
  - Concept-match (55B) and name-match (55A) paths both trigger story enrichment
  - Beat count, ordering, headlines, focus, node_ids, priority, archetypes, roles all unchanged
  - Subject, thesisHeadline, archetype unchanged
  - `businessContext` (54E) and `storyEnrichment` (55D) coexist correctly
  - `"Northwind"` subject → no `storyEnrichment`; only `businessContext` additive
  - Block structure fields verified (primaryMetric, executiveDecisions, businessRules, relationships, businessEvents, templateVoicing)
  - `enrichedFields = []` always
  - 0 unsupported statements (meaning in corpus)
  - Deterministic: two builds byte-identical
  - `apply_story_plan` stamps `storyEnrichment` into the deck schema correctly
  - Deck slide ordering identical with/without story enrichment
  - 54E regression: Northwind subject → only `businessContext` additive (set diff = `{"businessContext"}`)

- **14/14** `test_storyplan_wiring_54e.py` — all 54E guarantees preserved
- **12/12** `test_narrative_enrichment_55a.py` — all 55A guarantees preserved
- **17/17** `test_narrative_enrichment_55b.py` — all 55B guarantees preserved
- **31/31** `test_narrative_enrichment_55c.py` — all 55C guarantees preserved
- **Full backend regression:** standing baseline held — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`).

---

## 7. Remaining gaps / future work

1. **Surface rendering.** The `storyEnrichment` block reaches the stamped `storyPlan` in every deck schema as raw JSON. A frontend renderer pass would make the authored context visible to slide authors (e.g. as a tooltip on the story arc panel), not just present in the governed schema.
2. **Beat-level enrichment.** Individual beats (`StoryBeat`) carry `node_ids` and a `role`. A future phase could attach per-beat authored context (e.g. the authored business rule most relevant to the COMPLICATION beat's risk node). This would extend 55D's metadata block with a `beatEnrichment: list[dict]` field.
3. **Staged rollout.** `EKL_NARRATIVE_ADAPTER` stays OFF in production. Enabling it ships `storyEnrichment` on every authored-metric story plan.
4. **55E candidates:** `StoryBeat.support` bullet augmentation from authored relationships (definitional, append-only, idempotent).

---

## 8. Success criteria — met

- ✅ StoryPlan gains authored business context (`storyEnrichment` block on every StoryPlan whose subject resolves to an authored KPI).
- ✅ Story ordering unchanged (all beat roles, priorities, archetypes, focal points, node_ids unchanged).
- ✅ Zero unsupported statements (same definitional-only authored corpus, no beat wording changed).
- ✅ Zero governance regressions (all 54E + 55A + 55B + 55C tests pass; 3 pre-existing baseline failures only in full suite).
- ✅ Deterministic behaviour preserved (byte-identical across runs; flag-OFF byte-identical).

Stopped after successful implementation, as instructed.
