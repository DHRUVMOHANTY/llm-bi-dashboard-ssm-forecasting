# Phase 54G — Memo Intelligence Wiring

**Type:** wiring (feature-flagged, additive) · **Date:** 2026-07-06 · **Status:** complete, all outputs byte-identical

Phase 54A produced the canonical `BusinessContext`; 54B added the read-only Narrative Adapter; 54C–54F wired Narrative Authority, Decision Intelligence, StoryPlan and Dashboard to it. Phase 54G — the final consumer — **wires Memo generation to consume the Business Context through that same existing adapter** — only through the adapter's interfaces, only as additive read-only traceability, only behind the feature flag, and with the default (disabled) path **byte-identical** to before.

> No memo content, metric, highlight, recommendation, section, ordering or wording change. No EKL / parser / governance / narrative / decision / StoryPlan / dashboard changes. The adapter stays read-only and optional.

---

## 1. What was wired

The only file changed is the memo builder, `schema_assembler/memo_builder.py` — nothing else. Two additive changes:

1. **`build_executive_memo(..., adapter=None)`** — a new **optional** `adapter` parameter (default `None`, appended after the existing `bundle` / `plan` params so every current call is unaffected). The whole memo — metrics table, executive summary, highlights, recommendations, outlook, `decisionLayer`, the InsightGraph `sections`, and the rendered-figure manifest — is assembled *before* the adapter is consulted; none of it is touched.
2. **Additive `businessContext` key** — after the whole `schema` dict is assembled (including the optional `decisionLayer` / `sections` / figure manifest), an adapter-sourced context is attached **only when the adapter is available**:

```python
business_ctx = _business_context_from_adapter(adapter)
if business_ctx is not None:
    schema["businessContext"] = business_ctx
return schema
```

On the default path `business_ctx` is `None`, the key is never added, and the memo is byte-identical.

The consumption is a dedicated helper:

```python
def _business_context_from_adapter(adapter) -> dict | None:
    if adapter is None or not getattr(adapter, "is_available", False):
        return None            # absent / disabled / low-confidence → byte-identical path
    domain = adapter.business_domain()
    expl = adapter.explainability()
    return { "source": "narrative_adapter",
             "domain":        domain.to_dict() if domain else None,   # pack + confidence + lineage
             "resolvedKpis":  [k.to_dict() for k in adapter.resolved_kpis()],   # KPI traceability
             "businessRules": [r.to_dict() for r in adapter.business_rules()],  # business rules
             "relationships": [r.to_dict() for r in adapter.relationships()],
             "explainability": expl.to_dict() if expl else None,
             "confidence":    adapter.confidence() }
```

**Memo generation consumes adapter interfaces only.** The helper is **duck-typed** — `memo_builder.py` imports nothing from `enterprise_knowledge`, does not reference `BusinessContext` internals or `context.models`, and calls only the adapter's public methods (asserted by a test). The builder stays decoupled and dependency-light.

> **On "the existing adapter" and "no EKL changes":** the Phase-54B `NarrativeIntelligenceAdapter` lives under `enterprise_knowledge/context/`, so — exactly as in 54C–54F — the adapter was **not modified**; Memo reads only its already-published interfaces. The brief's required fields map cleanly onto them: **lineage + confidence** → `business_domain()` (+ every DTO's `lineage`); **KPI traceability** → `resolved_kpis()`; **business rules** → `business_rules()`; plus `relationships()` and `explainability()` for the full audit trail.

---

## 2. Feature flag & the disabled path

Enablement is entirely carried by the adapter (Phase 54B): an adapter is available only when it was built enabled (`EKL_NARRATIVE_ADAPTER` truthy, or `force_enabled=True`) **and** the schema resolved confidently. The builder does not read the env itself; it just checks `adapter.is_available`.

Consequently the wiring is inert unless a caller explicitly passes an *available* adapter:
- **No `adapter`** (every existing call site) → `business_context = None` → key absent → byte-identical.
- **Disabled adapter** → `is_available` False → `None` → byte-identical.
- **Low-confidence adapter** (unresolvable schema) → `is_available` False → `None` → byte-identical.
- **Available adapter** (flag on + confident schema) → additive `businessContext` key only; every memo field is unchanged.

**No live call site was modified** — wiring the call site (passing an adapter) is deferred to a later phase and lands behind the same flag. So in production today `build_executive_memo` returns a byte-identical memo.

---

## 3. Byte-identical & traceability guarantees

- The `businessContext` key is appended **only** when the adapter is available. Default path → key absent → identical memo (title, summary, metrics, highlights, recommendations, outlook, `decisionLayer`, `sections` — all untouched).
- The context is computed **after** the whole schema is assembled, so it structurally cannot influence any metric, highlight, recommendation, section or ordering.
- **Traceability preserved:** when present, every element of `businessContext` carries the adapter's lineage — a test asserts each resolved KPI and business rule carries `lineage.knowledgePack == "generic/crm"` (plus KPI id/name and rule severity/message), and that the attached context equals the adapter's own projection (no re-derivation).

---

## 4. Validation & Regression

- **11/11** new `test_memo_wiring_54g.py` tests pass. Because `build_executive_memo` runs fully from a DataFrame + `SemanticMetadata` (the shared `panel_df`/`meta` fixtures), these are **real end-to-end** memo builds (the builder's wall-clock `generatedAt` is frozen in-test so two builds are byte-comparable — orthogonal to the wiring):
  - no-adapter memo has **no** `businessContext` key;
  - disabled adapter and low-confidence adapter → **byte-identical** to no-adapter;
  - enabled adapter → the memo gains **only** the `businessContext` key, every pre-existing key identical;
  - metrics, highlights, recommendations, summary and sections are **unchanged** with the adapter (no content/recommendation/ordering change);
  - context is adapter-sourced and fully traced (pack/KPI/rules/relationships/confidence/lineage), and equals the adapter's own projection;
  - the wiring does **not** mutate the adapter or the context (fingerprints stable);
  - `memo_builder.py` imports no `enterprise_knowledge` / `context.models` (adapter-only);
  - `build_executive_memo` exposes an optional keyword `adapter` defaulting to `None` (existing callers unaffected).
- **Memo, dashboard, StoryPlan, presentation/wire, decision, governance, narrative and golden** suites pass — only the pre-existing `test_chinook_end_to_end_honest_narrative` shows in that slice (a standing baseline failure, unrelated to this wiring). Phase 54A–54F suites pass unchanged.
- **Full backend regression: standing baseline held** — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`). Every memo, governance, narrative, decision, StoryPlan, dashboard, presentation and golden output is byte-identical, because the default path emits the identical schema dict.

---

## 5. Performance

The wiring adds **one branch** on the default path (`adapter is None → return None`) after the schema is already built — effectively zero cost, no allocation, no context build. When an available adapter is supplied, the additive projection is the Phase-54B cost already measured (~0.2 ms), incurred only under the flag.

---

## 6. The 54x series — complete

Phase 54G completes the consumer wiring begun in 54A. Every downstream consumer now reads Business Context through the one shared read-only adapter, uniformly:

| Phase | Consumer | File | Attach point |
|---|---|---|---|
| 54C | Narrative Authority | `executive_narrative/narrative_authority.py` | `business_context` field, omitted from `to_dict()` when `None` |
| 54D | Decision Intelligence | `decision_intelligence/decision_engine.py` | both sufficient + insufficient packages |
| 54E | StoryPlan | `presentation_planner/plan.py` | frozen `StoryPlan.business_context` at construction |
| 54F | Dashboard | `query_dashboard/builder.py` | additive `businessContext` schema key |
| 54G | Memo | `schema_assembler/memo_builder.py` | additive `businessContext` schema key |

All five share the identical contract: an optional `adapter` param, a duck-typed `_business_context_from_adapter` helper (no EKL import), the additive key appended only when `is_available`, and a byte-identical default path.

**Future work (deferred, unchanged):** wire the call sites behind the flag (one byte-identical proof each), then route `businessContext.explainability` into a unified Explainability surface.

---

## 7. Success Criteria — met

- ✅ Memo generation wired to the Business Context via the existing adapter (optional `adapter` param + adapter-only consumption).
- ✅ Byte-identical outputs (default/disabled path proven end-to-end; goldens + full regression held).
- ✅ Zero regressions; no EKL / parser / governance / narrative / decision / StoryPlan / dashboard changes.
- ✅ Adapter remains read-only and optional; disabled path identical.
- ✅ Memo content, recommendations and ordering unchanged (business context attached only).
- ✅ Lineage, confidence, KPI traceability and business rules preserved; public APIs unchanged.

Stopped after successful integration, as instructed.
