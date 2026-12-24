# Phase 54A — Enterprise Intelligence Integration: Business Context Builder

**Type:** additive infrastructure · **Date:** 2026-07-05 · **Status:** complete, all outputs byte-identical

Today the Enterprise Knowledge Layer (EKL) is used mainly for **semantic resolution** — mapping columns to business concepts. This phase adds a reusable **Business Context Builder** that turns those already-resolved concepts into one canonical, immutable, deterministic **Business Context Object** for downstream consumers to eventually read from — *without wiring any consumer and without changing any behaviour*.

> No user-visible behaviour changes. No narratives, dashboards, presentations, memos, recommendations, scores or governance change. This is infrastructure only.

---

## 1. Architecture

```
Dataset → Semantic Parser → Enterprise Knowledge Layer (resolve)
                                   │
                                   ▼
                     Business Context Builder            ← NEW (this phase)
                                   │
                                   ▼
                     Business Context Object  (immutable, deterministic)
                                   │
        ┌───────────┬───────────┬──┴────────┬───────────┬───────────┐
     Narrative   StoryPlan   Decision    Dashboard  Presentation  Memo / Explainability
     (interfaces prepared — NOT wired in this phase)
```

The builder is a **new, fully self-contained subpackage**: `enterprise_knowledge/context/`. It **imports the existing resolver read-only** and **modifies no existing file** — not the parser, not the packs, not governance, not any consumer. That is what guarantees byte-identical outputs (§6).

**Files added (only additions):**
| File | Role |
|---|---|
| `enterprise_knowledge/context/models.py` | The immutable object model (16 frozen dataclasses) |
| `enterprise_knowledge/context/builder.py` | `build_business_context(...)` — the deterministic assembler |
| `enterprise_knowledge/context/interfaces.py` | 7 read-only consumer views (prepared, unwired) |
| `enterprise_knowledge/context/__init__.py` | Public exports |
| `tests/test_business_context_54a.py` | 16 tests (determinism / immutability / traceability / no-mutation) |

**Design invariants (enforced, not aspirational):**
- **Immutable** — every class is a `@dataclass(frozen=True)`; every collection is a `tuple`. Attempting to assign raises `FrozenInstanceError` (tested).
- **Deterministic** — no clocks, no randomness, no set-iteration in output. Ordering is the caller's column order or the pack's authored file order. `fingerprint()` (sha256 of canonical JSON) is stable across independent builds and across store reloads (tested).
- **No heuristics, no LLM, no AI** — every field is either a *resolution fact* (from the existing mapper) or an *authored-knowledge fact* lifted verbatim from the pack. Nothing is scored or generated here.
- **Traceable** — every business object carries a `BusinessLineage` back to its knowledge pack, concept, KPI, relationships, rules, reasoning, decision and confidence.
- **No duplicated metadata** — a KPI's `BusinessReasoning` is *shared by reference* with the metric it explains (asserted via object identity in tests), never copied.

---

## 2. Object Model

The canonical object is `BusinessContext`, composed of these authored contracts (all frozen):

| Contract | What it carries | Provenance |
|---|---|---|
| `BusinessDomain` | org, business_unit, domain, label, confidence, inherits, knowledge_source (`pack@version`), validation_status, embedding_active | resolver + pack meta |
| `BusinessMetric` | resolved **measure** column → concept, unit, aggregation, polarity, importance, confidence, KPI, reasoning | mapping + concept |
| `BusinessDimension` | resolved **dimension/time** column → concept, hierarchy, confidence | mapping + concept + dimensions.json |
| `BusinessKPI` | every authored KPI + data-quality contract, flagged `resolved_in_schema` | kpis.json |
| `BusinessReasoning` | business/operational meaning, causes, impact, decision, leading/lagging indicators, trigger | kpis.json (verbatim) |
| `BusinessRelationship` | from→to→type, with each endpoint's `resolved` flag | relationships.json |
| `BusinessRule` | id, concept, severity, message | business_rules.json |
| `BusinessEvent` | trigger, severity, affected KPIs, expected narrative, recommended decisions | narratives.business_events |
| `BusinessDecision` | executive decision text + trigger, lifted from a KPI decision or event recommendation | kpis.json / events (verbatim) |
| `BusinessNarrativeHint` | subject terms, motifs, templates (pass-through) | narratives.json |
| `BusinessLineage` | pack, source_module, concept, kpi, relationship_ids, rule_ids, event, decision_source, method, matched, confidence | every object |
| `BusinessConfidence` | value + method + source (never a bare float) | resolver |
| `ResolutionStep` | per-column: resolved / concept / role / method / matched / confidence / reason | mapper (the resolution trace) |
| `InheritanceEntry` | module → concept ids drawn from it (the inheritance trace) | pack effective set |
| `BusinessContextCompleteness` | deterministic counts + coverage + traceability flag | computed |

The `BusinessContext` also holds `resolution_trace`, `inheritance_trace`, `unresolved_columns` and `completeness`, and exposes `to_dict()` and `fingerprint()`.

**Every field required by the brief is present:** Resolved Domain, Resolved Concepts (metrics + dimensions), Resolved KPIs, Resolved Dimensions, Business Rules, Executive Reasoning, Relationships, Narrative Templates, Business Events, Executive Decisions, Validation Status, Knowledge Source, Embedding Confidence (per-metric `BusinessConfidence` + `embedding_active`), Resolution Trace, Inheritance Trace.

**Low-confidence fallback (honest by construction):** when the resolver returns `domain = "generic"` (its not-confident fallback), the builder returns an **empty/generic context** — it does **not** attribute a guessed pack's metadata. This mirrors the live path exactly (a generic resolution applies no domain profile).

---

## 3. Integration Points

`build_business_context(columns, *, tables=None, roles=None, org="generic", store=None)`:
- Calls the existing `resolve` (process store, live path) or `resolve_with_store` (explicit store, authoring/test path) — **the same resolution behaviour, unchanged**.
- Reads the chosen pack from the store and lifts its authored knowledge verbatim.
- Returns one `BusinessContext`. Never mutates the profile, the pack, or the store (asserted).

The layer is reachable only via `enterprise_knowledge.context`; the top-level `enterprise_knowledge/__init__.py` was **not touched**, so no existing import or symbol changed.

---

## 4. Future Consumers (prepared, NOT wired)

Seven read-only **views** are provided, one per future consumer. Each is a thin frozen lens over the same canonical object (no copying, no duplicated metadata) that returns only the slice a consumer will read:

| View | Exposes | For |
|---|---|---|
| `NarrativeContextView` | narrative_hint, reasoning, decisions | Narrative Authority |
| `StoryPlanContextView` | kpis, resolved_kpis, relationships, events | StoryPlan (ordering stays in StoryPlan) |
| `DecisionContextView` | decisions, reasoning, events, `decisions_for_kpi()` | Decision Intelligence |
| `DashboardContextView` | metrics, dimensions, kpis, rules | Dashboard (layout stays in the engine) |
| `PresentationContextView` | metrics, narrative_hint, decisions, reasoning | Presentation |
| `MemoContextView` | reasoning, decisions, narrative_hint, rules | Memo |
| `ExplainabilityContextView` | resolution_trace, inheritance_trace, unresolved_columns, `lineage_index()` | Explainability |

**No consumer is modified in this phase.** A later phase can migrate a consumer to read from its view instead of re-deriving business metadata — at which point the change is isolated and explainable.

**Explainability readiness:** `ExplainabilityContextView.lineage_index()` returns a flat `{objectRef → lineage}` map over every traced object, so any future recommendation built from this context can be explained end-to-end from the pack/concept/KPI/rule/relationship/confidence it stands on. Prepared, not wired.

---

## 5. Performance & Benchmark

Measured in-container over CRM / Marketing / HR / retail schemas (25-build median for time, `tracemalloc` peak for memory):

| Schema | Build (median) | Peak mem | Object size | Coverage | Deterministic | Traceable |
|---|---|---|---|---|---|---|
| CRM (10 cols) | **4.0 ms** | ~88 KB | 136 KB JSON | 1.00 | ✅ | ✅ |
| Marketing (10) | **3.5 ms** | ~89 KB | 136 KB | 1.00 | ✅ | ✅ |
| HR (10) | **3.3 ms** | ~88 KB | 137 KB | 1.00 | ✅ | ✅ |
| Retail (9) | **2.7 ms** | small | 27 KB | 1.00 | ✅ | ✅ |

- **Determinism:** three independent builds per schema produced one identical `fingerprint` each; fingerprints are stable across a store reload. Different schemas → different fingerprints.
- **Completeness (CRM example):** 9 metrics, 1 dimension, 20 KPIs (9 resolved-in-schema), 40 relationships, 15 rules, 10 events, 50 decisions, 20 reasoning blocks — coverage 1.0, traceability complete.
- **Traceability:** every business object across all schemas carried a lineage with a non-empty knowledge pack (`allTraceable = true`).
- **Cost:** average build ~3.4 ms and ~88 KB — negligible; the builder does no I/O beyond the already-cached store and no recomputation of resolution.

---

## 6. Regression & Byte-Identical Verification

- **16/16** new `test_business_context_54a.py` tests pass, including: two independent builds byte-identical (`to_dict` + `fingerprint`), frozen/immutable enforcement, full lineage on every object, reused-core lineage (HR `headcount` → `core/people`), no mutation of the pack, and **the resolver's output is identical before and after using the context layer**.
- **Full backend regression: standing baseline held** — only the 3 pre-existing, knowledge-unrelated failures remain (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`). No golden, narrative, dashboard, presentation, memo, embedding or governance output changed — **because no existing file was modified**.
- **EKL evaluation suite** (`test_ekl_evaluation_49.py`) unchanged and passing (19 business units, benchmarks byte-identical).

Byte-identical is guaranteed structurally, not just observed: the phase adds files and imports the resolver read-only; it changes no code on any existing path.

---

## 7. Future Work

1. **Wire consumers one at a time** (later phases), each migrating from re-derived metadata to its prepared view, with the resolver output frozen as the contract.
2. **Explainability surface** — expose `lineage_index()` behind the existing explainability path so a recommendation's provenance is a lookup, not a reconstruction.
3. **Context cache** — an optional per-schema memoisation keyed on the resolution fingerprint (the object is already immutable and hashable via `fingerprint()`), if profiling ever shows the ~3 ms build on a hot path.
4. **Cross-pack context** — when the future shared cores (`core/customer`, `core/org`) land, the inheritance trace already carries provenance to merge contexts across related packs.

---

## 8. Success Criteria — met

- ✅ Business Context Builder exists (one canonical, immutable, deterministic object).
- ✅ No runtime behaviour changes; no consumer wired.
- ✅ All outputs byte-identical (no existing file modified; resolver output proven unchanged).
- ✅ No regressions (standing baseline held).
- ✅ No governance / parser / layout / embedding changes.
- ✅ Deterministic, traceable, no heuristics, no LLM.

Stopped after successful integration, as instructed.
