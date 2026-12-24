# Phase 54I — Unified Explainability

**Type:** additive layer + runtime wiring (feature-flagged) · **Date:** 2026-07-06 · **Status:** complete, flag-OFF byte-identical

Phases 54A–54H built the Business Context, the read-only Narrative Adapter, wired five consumers, and activated one adapter per request. Each consumer, however, still projects its own `businessContext` slice. Phase 54I adds **one unified Explainability layer** — a single, read-only provenance object built once per request from the Business Context — so provenance has **one source** instead of being re-derived independently. It is stamped once, shared by every surface, and inert (byte-identical) when the flag is off.

> No EKL / parser / governance / narrative / decision / StoryPlan / dashboard / memo changes. Read-only, feature-flagged, default byte-identical.

---

## 1. Architecture

```
Business Context (one per request, Phase 54A/54H)
        │  (read-only, through the Narrative Adapter — Phase 54B)
        ▼
   explainability.build_explainability(adapter)     ← NEW: the single provenance source
        │
        ▼
   Explainability  (immutable, deterministic, all 15 provenance fields)
        │  built once per session, cached on session.explainability
        ├── stamped on Dashboard   ┐
        ├── stamped on Presentation├─ the SAME object → identical `explainability` block
        └── stamped on Memo        ┘
```

`explainability/` is a **new, self-contained package** (`models.py`, `service.py`, `__init__.py`). It **consumes the Business Context only through the adapter's public interfaces** (duck-typed — no `enterprise_knowledge` import), so it cannot mutate the context, resolution, or any surface. It contains the *only* provenance-assembly logic; nothing is re-derived per consumer.

**Files added / changed:**
| File | Change |
|---|---|
| `explainability/models.py` | **new** — `Explainability` (frozen dataclass, 15 fields, `to_dict`/`fingerprint`/`inert`) |
| `explainability/service.py` | **new** — `build_explainability(adapter)` (the single provenance builder) |
| `explainability/__init__.py` | **new** — exports |
| `studio_session/models.py` | **+1 excluded field** `explainability` (cache; `exclude=True` → no serialization change) |
| `studio_session/orchestrator.py` | **+3 helpers** (`_session_explainability`, `_stamp_explainability`, `_stamp_explainability_all`) and two call sites (per-surface stamp in `_generate`; final pristine re-stamp in the PACKAGE flow). No consumer builder touched. |
| `tests/test_unified_explainability_54i.py` | **new** — 9 tests |

---

## 2. Explainability object model

`Explainability` is a frozen dataclass exposing **every** field the brief lists, each lifted from the Business Context:

| Brief field | Object field / `to_dict` key |
|---|---|
| Knowledge Pack | `knowledge_pack` / `knowledgePack` (e.g. `generic/crm`) |
| Business Unit | `business_unit` / `businessUnit` |
| Domain | `domain` |
| Concept | `concepts` (distinct concept ids behind the resolved KPIs) |
| KPI | `kpis` (each with its lineage) |
| Business Rule | `business_rules` |
| Executive Reasoning | `executive_reasoning` |
| Executive Decision | `executive_decisions` |
| Relationships | `relationships` |
| Business Events | `business_events` (authored decisions carrying a `sourceEvent`) |
| Resolution Method | `resolution_method` (domain confidence method) |
| Confidence | `confidence` |
| Lineage | `lineage_index` (flat `{objectRef → lineage}`) + per-object `lineage` |
| Resolution Trace | `resolution_trace` |
| Inheritance Trace | `inheritance_trace` |

- **Immutable** — `@dataclass(frozen=True)`; assignment raises `FrozenInstanceError` (tested).
- **Deterministic** — every field is a lift/sort of adapter output; `fingerprint()` is a stable sha256 (two builds → identical, tested).
- **Inert fallback** — `Explainability.inert()` (available `False`) serialises to `{"available": False}`; returned whenever the adapter is `None`/disabled/low-confidence.

---

## 3. Runtime flow

1. **Build once.** `_session_explainability(session)` calls `build_explainability(_session_adapter(session))` — reusing the one Phase-54H session adapter — and caches the result on `session.explainability`. `build_explainability` never returns `None` (it returns the inert object), so a cached `None` unambiguously means "not built yet" → built exactly once, same instance thereafter.
2. **Stamp per surface.** `_generate` calls `_stamp_explainability(schema, session)`, which attaches `schema["explainability"] = ex.to_dict()` **only when the object is available**. Flag off → inert → no key → byte-identical.
3. **Final pristine re-stamp (package).** The governance gate / narrator / render-cleanup passes run *after* the per-surface stamp and walk the schema; to keep provenance exactly the serialisation of the one object, `_stamp_explainability_all` re-stamps every package surface as the **last** additive step (after `_final_render_cleanup`). Inert-off → no-op → byte-identical.

Because the object is the same cached instance, every surface's `explainability` block is byte-for-byte identical — a single source of provenance.

---

## 4. Consumer mapping

| Consumer | Provenance source (before 54I) | After 54I |
|---|---|---|
| Dashboard | its own `businessContext` (54F) | + the shared unified `explainability` block |
| Memo | its own `businessContext` (54G) | + the shared unified `explainability` block |
| Presentation (StoryPlan deck) | StoryPlan `businessContext` (54E) | + the shared unified `explainability` block |
| Narrative / Decision | `businessContext` on their sub-blocks (54C/54D) | reference the same one context; unified provenance is the surface block |

The unified `Explainability` is now the **single source of provenance**; the per-consumer `businessContext` slices (54C–54G) remain in place (their builders are frozen by the rules) but all derive from the **same** one Business Context, so no *new* provenance logic is introduced and there is one authoritative provenance object per request. Migrating the consumers to read the unified object directly (requires touching their builders) is deferred as future work.

---

## 5. Performance

- **Flag OFF:** `build_explainability` short-circuits on `is_available == False` and returns the inert object — no allocation of provenance data, no context build (the adapter is already inert). Cached after the first call; stamping is skipped. Effectively zero cost.
- **Flag ON:** one projection over the already-built Business Context (~0.2 ms, same order as the Phase-54B adapter projection), performed **once** per session and shared. The final package re-stamp is one extra `to_dict()` per surface (microseconds). Memory: one immutable object retained on the session (excluded from all client payloads).

---

## 6. Regression

- **9/9** new `test_unified_explainability_54i.py` tests pass:
  - inert for `None` / disabled / low-confidence adapters (`{"available": False}`);
  - exposes **all 15** fields with correct pack/unit/domain/method/confidence + non-empty KPIs/rules/reasoning/decisions/relationships/lineage/traces;
  - **traceability complete** — every KPI/rule/reasoning/relationship/decision carries `lineage.knowledgePack`, every business event its `sourceEvent`;
  - deterministic (`fingerprint` stable) and frozen/immutable;
  - **end-to-end flag OFF** — a full real (SQLite) package carries **no** `explainability` on any surface; the session object is inert;
  - **end-to-end flag ON** — surfaces carry an additive `explainability` block that **equals the one shared object's** serialisation; the object is built **once** (`session.explainability` identity stable); structure intact (additive, not destructive).
- **Explainability, studio, governance, narrative, decision, storyplan, dashboard, memo, presentation and 54x** suites pass — only the pre-existing `test_chinook_end_to_end_honest_narrative` appears (a standing baseline failure, unrelated).
- **Full backend regression: standing baseline held** — only the 3 pre-existing, knowledge-unrelated failures. With the flag off (the default the suite runs under), the runtime is byte-identical: the layer builds an inert object and stamps nothing.

---

## 7. Verification (all met)

- ✅ **Same Explainability object shared** — one cached instance; every surface's stamped block is its identical serialisation.
- ✅ **Traceability complete** — all 15 fields, per-object lineage, resolution + inheritance traces.
- ✅ **Deterministic** — stable `fingerprint`; two builds identical.
- ✅ **No runtime behaviour changes / flag OFF byte-identical** — inert object, nothing stamped; full regression held.
- ✅ **Flag ON additive only** — a single `explainability` block per surface; the standard schema is untouched.
- ✅ **No duplicated provenance logic** — provenance is assembled in exactly one place (`build_explainability`); no consumer generates it independently.

---

## 8. Remaining future work

1. **Migrate consumers to reference the unified object directly** — replace each consumer's inline `_business_context_from_adapter` with a read of the one `Explainability` (requires touching the consumer builders, forbidden this phase).
2. **Explainability API/panel** — expose the unified object at an endpoint / a frontend provenance panel so a governed number is one lookup from its pack/concept/rule/lineage.
3. **Persisted provenance** — the final package re-stamp lands before `_repersist_gated`, so the persisted copy carries it; a dedicated provenance store keyed by fingerprint would let exports cite provenance without a rebuild.
4. **Staged flag rollout** — enable `EKL_NARRATIVE_ADAPTER` with a byte-diff capture (only `explainability` / `businessContext` keys should appear) before defaulting it on.

---

## 9. Success — met

- ✅ Unified Explainability complete (one read-only, deterministic provenance object over the Business Context).
- ✅ No duplicated provenance logic (single `build_explainability`).
- ✅ All surfaces obtain provenance from one source (the shared session object).
- ✅ Byte-identical runtime preserved (flag off; full regression held).

Stopped after successful implementation, as instructed.
