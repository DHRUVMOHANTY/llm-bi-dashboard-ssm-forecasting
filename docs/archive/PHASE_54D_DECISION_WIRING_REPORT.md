# Phase 54D — Decision Intelligence Wiring

**Type:** wiring (feature-flagged, additive) · **Date:** 2026-07-06 · **Status:** complete, all outputs byte-identical

Phase 54A produced the canonical `BusinessContext`; Phase 54B added the read-only Narrative Adapter; Phase 54C wired Narrative Authority to it. Phase 54D **wires Decision Intelligence to consume the Business Context through that same existing adapter** — only through the adapter's interfaces, only as additive read-only traceability, only behind the feature flag, and with the default (disabled) path **byte-identical** to before.

> No new recommendations, no ranking change, no scoring change, no wording. No EKL / parser / governance / StoryPlan / narrative-wording / dashboard / presentation / memo changes. The adapter stays read-only and optional.

---

## 1. What was wired

The only files changed are the Decision Intelligence engine and its model — nothing else. Two additive changes:

1. **`build_decision_package(*, metric=None, authority=None, rc=None, bundle=None, recommendations=None, ranking=None, adapter=None)`** — a new **keyword-only, optional** `adapter` parameter (default `None`). Every existing input to the decision is fixed *before* the adapter is consulted; the sufficiency gate, canonical-decision extraction, opportunity ranking, six-dimension scoring, confidence, evidence and cost-of-inaction are all **untouched**.
2. **`DecisionPackage.business_context: dict | None = None`** — a new optional field holding adapter-sourced traceability. It is `None` on the default path and is **omitted from `to_dict()` when `None`**, so the package and every stamped surface are byte-identical.

The consumption is a dedicated helper:

```python
def _business_context_from_adapter(adapter) -> dict | None:
    if adapter is None or not getattr(adapter, "is_available", False):
        return None            # absent / disabled / low-confidence → byte-identical path
    domain = adapter.business_domain()
    expl = adapter.explainability()
    return { "source": "narrative_adapter",
             "domain":              domain.to_dict() if domain else None,
             "executiveDecisions":  [d.to_dict() for d in adapter.executive_decisions()],
             "executiveReasoning":  [r.to_dict() for r in adapter.executive_reasoning()],
             "businessRules":       [r.to_dict() for r in adapter.business_rules()],
             "resolvedKpis":        [k.to_dict() for k in adapter.resolved_kpis()],
             "explainability":      expl.to_dict() if expl else None,
             "confidence":          adapter.confidence() }
```

`business_ctx` is computed once (after all decision inputs are frozen) and attached to the returned package on **both** exit paths — the sufficient package **and** the honest "insufficient evidence" package — so traceability rides along without ever influencing which package is produced.

**Decision Intelligence consumes adapter interfaces only.** The helper is **duck-typed** — `decision_engine.py` imports nothing from `enterprise_knowledge`, does not reference `BusinessContext` internals or `context.models`, and calls only the adapter's public methods (asserted by a test). Decision Intelligence stays decoupled and dependency-light.

> **On "consume the Business Context through the existing adapter":** Phase 54B's `NarrativeIntelligenceAdapter` is the one shared read-only projection over the canonical context. Decision Intelligence reads the decision-relevant slice of it (domain, executive decisions, reasoning, rules, resolved KPIs, confidence, lineage) — it never re-derives business metadata and never reaches past the adapter.

---

## 2. Feature flag & the disabled path

Enablement is entirely carried by the adapter (Phase 54B): an adapter is available only when it was built enabled (`EKL_NARRATIVE_ADAPTER` truthy, or `force_enabled=True`) **and** the schema resolved confidently. Decision Intelligence does not read the env itself; it just checks `adapter.is_available`.

Consequently the wiring is inert unless a caller explicitly passes an *available* adapter:
- **No `adapter`** (every existing call site) → `business_context = None` → `to_dict()` byte-identical.
- **Disabled adapter** (`disabled_adapter()`, or default-factory with the flag off) → `is_available` False → `None` → byte-identical.
- **Low-confidence adapter** (unresolvable schema) → `is_available` False → `None` → byte-identical.
- **Available adapter** (flag on + confident schema) → additive `businessContext` key only; the decision is unchanged.

**No live call site was modified** — wiring the call site (passing an adapter) is deferred to a later phase and lands behind the same flag. So in production today the behaviour is unchanged, and the surface adapters (`inject_dashboard` / `inject_memo` / `inject_presentation`, unmodified) stamp a byte-identical `decisionIntelligence` block.

---

## 3. Byte-identical & traceability guarantees

- `DecisionPackage.to_dict()` builds the identical dict as before and appends `businessContext` **only** when non-`None`. Default path → key absent → identical. `card()` and the surface adapters are unchanged.
- The additive context is computed **after** every decision input is fixed, so it structurally cannot feed scoring, ranking, evidence selection or the sufficiency verdict — proven by a test that asserts `recommended_action`, `alternative_action`, `decision_score`, `decision_confidence`, `opportunities` and `supporting_evidence` are identical with and without an enabled adapter.
- **Traceability preserved:** when present, every element of `businessContext` carries the adapter's lineage (`knowledgePack`, concept, rule, reasoning, decision, confidence) — a test asserts `executiveReasoning` and `businessRules` entries each carry `lineage.knowledgePack == "generic/crm"`, and that the attached context equals the adapter's own projection (no re-derivation).

---

## 4. Validation & Regression

- **12/12** new `test_decision_wiring_54d.py` tests pass, including:
  - no-adapter output has **no** `businessContext` key and the exact original 15-key set;
  - disabled adapter output **equals** no-adapter output;
  - the **insufficient-evidence** path is byte-identical without an adapter and additive-only with one (the honest `sufficient=False` verdict preserved);
  - enabled adapter changes **only** the additive key — every pre-existing field is identical;
  - recommendation, alternative, score, confidence, opportunities and evidence are **unchanged** with the adapter (no new recommendation, no re-ranking);
  - attached context is adapter-sourced and fully traced, and equals the adapter's own projection;
  - the wiring does **not** mutate the adapter or the context (fingerprints stable before/after);
  - a low-confidence adapter adds nothing;
  - the dashboard / memo / presentation injections are byte-identical when disabled;
  - `decision_engine.py` imports no `enterprise_knowledge` / `context.models` (adapter-only);
  - the existing public call signature still works.
- **Phase 54A / 54B / 54C** suites pass unchanged (52 combined green).
- **Decision, governance, narrative, StoryPlan, dashboard, presentation, memo and golden** suites pass — only the pre-existing `test_chinook_end_to_end_honest_narrative` shows in that slice (a standing baseline failure, unrelated to knowledge/decision wiring).
- **Full backend regression: standing baseline held** — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`). Every decision, governance, narrative, StoryPlan, dashboard, presentation, memo and golden output is byte-identical, because the default path emits the identical package dict.

---

## 5. Performance

The wiring adds **one branch** on the default path (`adapter is None → return None`) — effectively zero cost, no allocation, no context build. When an available adapter is supplied, the additive projection is the Phase-54B cost already measured (~0.2 ms), incurred only under the flag.

---

## 6. Future Work

1. **Wire the call site** (later phase): pass an available adapter into `build_decision_package` where a schema/context is in scope, behind the flag, with its own byte-identical proof before enabling.
2. **Route the traceability into Explainability** — surface `businessContext.explainability` so a leadership decision's provenance (which pack/concept/rule/KPI it stands on) is a lookup.
3. **Extend the pattern** — the same adapter-only, flag-gated, additive-traceability wiring applies to StoryPlan, Dashboard, Presentation and Memo in subsequent 54x phases.

---

## 7. Success Criteria — met

- ✅ Decision Intelligence wired to the Business Context via the existing adapter (optional `adapter` param + adapter-only consumption).
- ✅ Byte-identical outputs (default/disabled path; decision, surfaces, goldens + full regression held).
- ✅ Zero regressions; no EKL / parser / governance / StoryPlan / narrative-wording / dashboard / presentation / memo changes.
- ✅ Adapter remains read-only and optional; disabled path identical.
- ✅ No new recommendations generated; recommendation ranking unchanged (only business context exposed).
- ✅ Traceability preserved (pack, concept, rule, reasoning, confidence, lineage); public APIs unchanged.

Stopped after successful integration, as instructed.
