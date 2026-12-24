# Phase 54C — Narrative Intelligence Wiring

**Type:** wiring (feature-flagged, additive) · **Date:** 2026-07-06 · **Status:** complete, all outputs byte-identical

Phase 54A produced the canonical `BusinessContext`; Phase 54B added the read-only Narrative Adapter. Phase 54C **wires Narrative Authority to consume that adapter** — but only through the adapter's interfaces, only as additive read-only traceability, only behind a feature flag, and with the default (disabled) path **byte-identical** to before.

> No wording, no new narratives, no heuristics, no LLM. No EKL / parser / governance / StoryPlan / dashboard / presentation / memo changes. The adapter stays read-only and optional.

---

## 1. What was wired

The only file changed is the wiring target, `executive_narrative/narrative_authority.py`. Two additive changes:

1. **`build_narrative_authority(rc, *, legacy_hint=None, decision=None, adapter=None)`** — a new **keyword-only, optional** `adapter` parameter (default `None`). The archetype / headline / decision / confidence / rationale logic is **untouched**; the adapter is consulted only *after* the canonical narrative is fully computed.
2. **`NarrativeAuthority.business_context: dict | None = None`** — a new optional field holding adapter-sourced traceability. It is `None` on the default path and is **omitted from `to_dict()` when `None`**, so the governed narrative and every stamped surface are byte-identical.

A dedicated helper does the consumption:

```python
def _business_context_from_adapter(adapter) -> dict | None:
    if adapter is None or not getattr(adapter, "is_available", False):
        return None            # absent / disabled / low-confidence → byte-identical path
    return { "source": "narrative_adapter",
             "domain": adapter.business_domain().to_dict(),
             "resolvedKpis":        [k.to_dict() for k in adapter.resolved_kpis()],
             "executiveReasoning":  [r.to_dict() for r in adapter.executive_reasoning()],
             "businessRules":       [r.to_dict() for r in adapter.business_rules()],
             "relationships":       [r.to_dict() for r in adapter.relationships()],
             "executiveDecisions":  [d.to_dict() for d in adapter.executive_decisions()],
             "narrativeHints":      adapter.narrative_hints().to_dict(),
             "explainability":      adapter.explainability().to_dict(),
             "confidence":          adapter.confidence() }
```

**Narrative Authority consumes adapter interfaces only.** The helper is **duck-typed** — `narrative_authority.py` imports nothing from `enterprise_knowledge`, does not reference `BusinessContext` internals or `context.models`, and calls only the adapter's public methods (asserted by a test). This keeps Narrative Authority decoupled and dependency-light.

> **On "replace direct business metadata access":** Narrative Authority had **no** direct EKL/pack business-metadata access to begin with — it computes the narrative from the `EntityRootCause`. Phase 54C therefore establishes the adapter as the *sole* channel through which Narrative Authority may ever surface business context, so the "adapter-only" invariant holds by construction going forward.

---

## 2. Feature flag & the disabled path

Enablement is entirely carried by the adapter (Phase 54B): an adapter is available only when it was built enabled (`EKL_NARRATIVE_ADAPTER` truthy, or `force_enabled=True`) **and** the schema resolved confidently. Narrative Authority does not read the env itself; it just checks `adapter.is_available`.

Consequently the wiring is inert unless a caller explicitly passes an *available* adapter:
- **No `adapter`** (every existing call site) → `business_context = None` → `to_dict()` byte-identical.
- **Disabled adapter** (`disabled_adapter()`, or default-factory with the flag off) → `is_available` False → `None` → byte-identical.
- **Low-confidence adapter** (unresolvable schema) → `is_available` False → `None` → byte-identical.
- **Available adapter** (flag on + confident schema) → additive `businessContext` key only; the verdict is unchanged.

**No live call site was modified** — wiring the call site (passing an adapter) is deferred to a later phase and lands behind the same flag. So in production today the behaviour is unchanged.

---

## 3. Byte-identical & traceability guarantees

- `NarrativeAuthority.to_dict()` builds the identical dict as before and appends `businessContext` **only** when non-`None`. Default path → key absent → identical.
- `executive_narrative/governance.py` (unmodified) stamps `auth.to_dict()` onto the dashboard / presentation / memo schemas; with the key absent, every surface is byte-identical.
- **Traceability preserved:** when present, every element of `businessContext` carries the adapter's lineage (`knowledgePack`, concept, rule, reasoning, decision, confidence) — a test asserts `executiveReasoning` and `businessRules` entries each carry `lineage.knowledgePack == "generic/crm"`, and that the attached context equals the adapter's own projection (no re-derivation).

---

## 4. Validation & Regression

- **10/10** new `test_narrative_wiring_54c.py` tests pass, including:
  - no-adapter output has **no** `businessContext` key and the exact original key set;
  - disabled adapter output **equals** no-adapter output;
  - governance stamping carries no `businessContext` when disabled;
  - enabled adapter changes **only** the additive key — every pre-existing field is identical (verdict unchanged);
  - attached context is adapter-sourced and fully traced;
  - the wiring does **not** mutate the adapter or the context (fingerprints stable before/after);
  - a low-confidence adapter adds nothing;
  - the existing public call signature still works.
- **`test_narrative_authority_36.py`** (the Phase-36 governance suite) passes unchanged — the central stasis / one-narrative / audit guarantees are intact.
- **Phase 54A/54B** suites pass; the 54B "unwired" assertion was updated to its 54C successor: *Narrative Authority consumes adapter interfaces only (no `enterprise_knowledge` import, no `context.models`)*.
- **Full backend regression: standing baseline held** — only the 3 pre-existing, knowledge-unrelated failures. Narrative, governance, StoryPlan, dashboard, presentation, memo, embedding and Business-Context goldens are all byte-identical, because the default path emits the identical narrative dict.

---

## 5. Performance

The wiring adds **one branch** on the default path (`adapter is None → return None`) — effectively zero cost, no allocation, no context build. When an available adapter is supplied, the additive projection is the Phase-54B cost already measured (~0.2 ms), incurred only under the flag.

---

## 6. Future Work

1. **Wire the call site** (later phase): pass an available adapter into `build_narrative_authority` where a schema/context is in scope, behind the flag, with its own byte-identical proof before enabling.
2. **Consume the traceability in Explainability** — route `businessContext.explainability` into the existing explainability surface so a governed narrative's provenance is a lookup.
3. **Extend the pattern** — the same adapter-only, flag-gated, additive-traceability wiring applies to StoryPlan, Dashboard, Presentation and Memo in subsequent 54x phases.

---

## 7. Success Criteria — met

- ✅ Narrative Authority wired to the Narrative Adapter (optional `adapter` param + adapter-only consumption).
- ✅ Byte-identical outputs (default/disabled path; goldens + full regression held).
- ✅ Zero regressions; no EKL / parser / governance / StoryPlan / dashboard / presentation / memo changes.
- ✅ Adapter remains read-only and optional; disabled path identical.
- ✅ Traceability preserved (pack, concept, rule, reasoning, confidence, lineage); public APIs unchanged.

Stopped after successful integration, as instructed.
