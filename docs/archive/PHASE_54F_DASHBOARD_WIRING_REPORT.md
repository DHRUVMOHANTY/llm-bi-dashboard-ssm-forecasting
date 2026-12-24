# Phase 54F — Dashboard Intelligence Wiring

**Type:** wiring (feature-flagged, additive) · **Date:** 2026-07-06 · **Status:** complete, all outputs byte-identical

Phase 54A produced the canonical `BusinessContext`; 54B added the read-only Narrative Adapter; 54C/54D/54E wired Narrative Authority, Decision Intelligence and StoryPlan to it. Phase 54F **wires Dashboard generation to consume the Business Context through that same existing adapter** — only through the adapter's interfaces, only as additive read-only traceability, only behind the feature flag, and with the default (disabled) path **byte-identical** to before.

> No chart, KPI, layout, filter, formatting or quality-score change. No EKL / parser / governance / narrative / StoryPlan / widget / layout changes. The adapter stays read-only and optional.

---

## 1. What was wired

The only file changed is the dashboard generator, `query_dashboard/builder.py` — nothing else. Two additive changes:

1. **`build_query_dashboard(..., adapter=None)`** — a new **optional** `adapter` parameter (default `None`, appended after the existing `bundle` / `plan` params so every existing positional/keyword call is unaffected). The entire dashboard — KPI selection, section plan, widgets, charts, filters, layout, executive summary, forecast section and the quality score/auto-repair — is assembled *before* the adapter is consulted; none of it is touched.
2. **Additive `businessContext` key** — after the whole `schema` dict is assembled (including the optional `intelligence`/`decisionLayer` blocks), an adapter-sourced context is attached **only when the adapter is available**:

```python
business_ctx = _business_context_from_adapter(adapter)
if business_ctx is not None:
    schema["businessContext"] = business_ctx
return schema
```

On the default path `business_ctx` is `None`, the key is never added, and the schema is byte-identical.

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
             "businessRules": [r.to_dict() for r in adapter.business_rules()],  # rules
             "relationships": [r.to_dict() for r in adapter.relationships()],
             "explainability": expl.to_dict() if expl else None,
             "confidence":    adapter.confidence() }
```

**Dashboard generation consumes adapter interfaces only.** The helper is **duck-typed** — `builder.py` imports nothing from `enterprise_knowledge`, does not reference `BusinessContext` internals or `context.models`, and calls only the adapter's public methods (asserted by a test). The builder stays decoupled and dependency-light.

> **On "the existing adapter" and "no EKL changes":** the Phase-54B `NarrativeIntelligenceAdapter` lives under `enterprise_knowledge/context/`, so — exactly as in 54C/54D/54E — the adapter was **not modified**; Dashboard reads only its already-published interfaces. The brief's required fields map cleanly onto them: **lineage + confidence** → `business_domain()` (+ every DTO's `lineage`); **rules** → `business_rules()`; **KPI traceability** → `resolved_kpis()` (id/name/concept/lineage per KPI); plus `relationships()` and `explainability()` for the full audit trail.

---

## 2. Feature flag & the disabled path

Enablement is entirely carried by the adapter (Phase 54B): an adapter is available only when it was built enabled (`EKL_NARRATIVE_ADAPTER` truthy, or `force_enabled=True`) **and** the schema resolved confidently. The builder does not read the env itself; it just checks `adapter.is_available`.

Consequently the wiring is inert unless a caller explicitly passes an *available* adapter:
- **No `adapter`** (every existing call site) → `business_context = None` → key absent → byte-identical.
- **Disabled adapter** → `is_available` False → `None` → byte-identical.
- **Low-confidence adapter** (unresolvable schema) → `is_available` False → `None` → byte-identical.
- **Available adapter** (flag on + confident schema) → additive `businessContext` key only; every widget/layout/quality field is unchanged.

**No live call site was modified** — wiring the call site (passing an adapter) is deferred to a later phase and lands behind the same flag. So in production today `build_query_dashboard` returns a byte-identical schema.

---

## 3. Byte-identical & traceability guarantees

- The `businessContext` key is appended **only** when the adapter is available. Default path → key absent → identical dashboard schema (KPIs, charts, sections, layout, filters, forecast, executive summary, quality — all untouched).
- The context is computed **after** the whole schema is assembled, so it structurally cannot influence any KPI, chart, dimension, layout entry, filter, formatting or the quality score / auto-repair.
- **Traceability preserved:** when present, every element of `businessContext` carries the adapter's lineage — a test asserts each resolved KPI and business rule carries `lineage.knowledgePack == "generic/crm"` (plus KPI id/name and rule severity/message), and that the attached context equals the adapter's own projection (no re-derivation).

---

## 4. Validation & Regression

- **10/10** new `test_dashboard_wiring_54f.py` tests pass. Because `build_query_dashboard` needs a live semantic runtime, the tests prove the wiring **contract** in isolation (the full-schema byte-identical proof is covered by the dashboard regression suites, whose default path adds nothing):
  - no adapter → helper returns `None`, the additive-attach adds **no** `businessContext` key;
  - disabled adapter and low-confidence adapter → identical to no-adapter;
  - enabled adapter → the attach adds **only** the `businessContext` key, every pre-existing key identical;
  - context is adapter-sourced and fully traced (pack/KPI/rules/relationships/confidence/lineage), and equals the adapter's own projection;
  - the projection is deterministic and does **not** mutate the adapter or context (fingerprints stable);
  - `builder.py` imports no `enterprise_knowledge` / `context.models` (adapter-only);
  - `build_query_dashboard` exposes an optional keyword `adapter` defaulting to `None` (existing callers unaffected).
- **Dashboard, StoryPlan, presentation/wire, decision, governance, narrative, memo and golden** suites pass — only the pre-existing `test_chinook_end_to_end_honest_narrative` shows in that slice (a standing baseline failure, unrelated to this wiring). Phase 54A–54E suites pass unchanged.
- **Full backend regression: standing baseline held** — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`). Every dashboard, governance, narrative, decision, StoryPlan, presentation, memo and golden output is byte-identical, because the default path emits the identical schema dict.

---

## 5. Performance

The wiring adds **one branch** on the default path (`adapter is None → return None`) after the schema is already built — effectively zero cost, no allocation, no context build. When an available adapter is supplied, the additive projection is the Phase-54B cost already measured (~0.2 ms), incurred only under the flag.

---

## 6. Future Work

1. **Wire the call site** (later phase): pass an available adapter into `build_query_dashboard` where a schema/context is in scope, behind the flag, with its own byte-identical proof before enabling.
2. **Route the traceability into Explainability** — surface `businessContext.explainability` so a dashboard's KPIs and rules are explainable from the pack/concept they stand on.
3. **Complete the pattern** — Memo is the remaining consumer for the same adapter-only, flag-gated, additive-traceability wiring in the next 54x phase.

---

## 7. Success Criteria — met

- ✅ Dashboard generation wired to the Business Context via the existing adapter (optional `adapter` param + adapter-only consumption).
- ✅ Byte-identical outputs (default/disabled path; dashboard, goldens + full regression held).
- ✅ Zero regressions; no EKL / parser / governance / narrative / StoryPlan / widget / layout changes.
- ✅ Adapter remains read-only and optional; disabled path identical.
- ✅ Charts, KPIs, layout and formatting unchanged (only business context exposed).
- ✅ Lineage, confidence, rules and KPI traceability preserved; public APIs unchanged.

Stopped after successful integration, as instructed.
