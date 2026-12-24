# Phase 54E — StoryPlan Intelligence Wiring

**Type:** wiring (feature-flagged, additive) · **Date:** 2026-07-06 · **Status:** complete, all outputs byte-identical

Phase 54A produced the canonical `BusinessContext`; 54B added the read-only Narrative Adapter; 54C/54D wired Narrative Authority and Decision Intelligence to it. Phase 54E **wires StoryPlan (the Presentation Planner) to consume the Business Context through that same existing adapter** — only through the adapter's interfaces, only as additive read-only traceability, only behind the feature flag, and with the default (disabled) path **byte-identical** to before.

> No new story arcs, no ordering change, no beat/focal-beat change, no rhythm change, no wording. No EKL / parser / governance / narrative / dashboard / presentation / memo changes. The adapter stays read-only and optional.

---

## 1. What was wired

The only files changed are the StoryPlan model and its plan builder — nothing else. Two additive changes:

1. **`plan_story(graph, thesis=None, *, adapter=None)`** — a new **keyword-only, optional** `adapter` parameter (default `None`). The entire arc — beat selection, SCQA ordering, archetype resolution, focal-number choice and `_rhythm` — is built and frozen *before* the adapter is consulted; none of it is touched.
2. **`StoryPlan.business_context: dict | None = None`** — a new optional field on the frozen dataclass, passed at construction and holding adapter-sourced traceability. It is `None` on the default path and is **omitted from `to_dict()` when `None`**, so both the plan and the `storyPlan` block stamped onto a live deck are byte-identical.

The consumption is a dedicated helper:

```python
def _business_context_from_adapter(adapter) -> dict | None:
    if adapter is None or not getattr(adapter, "is_available", False):
        return None            # absent / disabled / low-confidence → byte-identical path
    domain = adapter.business_domain()
    expl = adapter.explainability()
    decisions = [d.to_dict() for d in adapter.executive_decisions()]
    return { "source": "narrative_adapter",
             "domain":             domain.to_dict() if domain else None,   # pack + confidence + lineage
             "resolvedKpis":       [k.to_dict() for k in adapter.resolved_kpis()],
             "relationships":      [r.to_dict() for r in adapter.relationships()],
             "businessEvents":     [d for d in decisions if d.get("sourceEvent")],
             "executiveDecisions": decisions,
             "explainability":     expl.to_dict() if expl else None,
             "confidence":         adapter.confidence() }
```

The context is computed after the arc is complete and passed straight into the `StoryPlan(...)` constructor (a single exit point), so it rides along as read-only lineage without ever influencing which beats exist or in what order.

**StoryPlan consumes adapter interfaces only.** The helper is **duck-typed** — `plan.py` imports nothing from `enterprise_knowledge`, does not reference `BusinessContext` internals or `context.models`, and calls only the adapter's public methods (asserted by a test). StoryPlan stays decoupled and dependency-light.

> **On "the existing adapter" and "no EKL changes":** the Phase-54B `NarrativeIntelligenceAdapter` lives under `enterprise_knowledge/context/`, so — exactly as in 54C/54D — the adapter was **not modified**; StoryPlan reads only its already-published interfaces. The brief's required fields map cleanly onto them: **pack + confidence + lineage** → `business_domain()`; **KPI** → `resolved_kpis()`; **relationships** → `relationships()`; **business events** → the authored-decision channel `executive_decisions()`, each `BusinessDecisionContext` carrying its `sourceEvent` + lineage (which is exactly how the 54A context folds events into decisions). `businessEvents` is the `sourceEvent`-bearing subset, surfaced explicitly.

---

## 2. Feature flag & the disabled path

Enablement is entirely carried by the adapter (Phase 54B): an adapter is available only when it was built enabled (`EKL_NARRATIVE_ADAPTER` truthy, or `force_enabled=True`) **and** the schema resolved confidently. StoryPlan does not read the env itself; it just checks `adapter.is_available`.

Consequently the wiring is inert unless a caller explicitly passes an *available* adapter:
- **No `adapter`** (every existing call site) → `business_context = None` → `to_dict()` byte-identical.
- **Disabled adapter** (`disabled_adapter()`, or default-factory with the flag off) → `is_available` False → `None` → byte-identical.
- **Low-confidence adapter** (unresolvable schema) → `is_available` False → `None` → byte-identical.
- **Available adapter** (flag on + confident schema) → additive `businessContext` key only; the arc is unchanged.

**No live call site was modified** — wiring the call site (passing an adapter) is deferred to a later phase and lands behind the same flag. So in production today `plan_story`, `inject_focal_beats` and `apply_story_plan` behave exactly as before, and the stamped `storyPlan` block is byte-identical.

---

## 3. Byte-identical & traceability guarantees

- `StoryPlan.to_dict()` builds the identical dict as before and appends `businessContext` **only** when non-`None`. Default path → key absent → identical. `apply_story_plan` stamps `plan.to_dict()`, so a live deck's `storyPlan` block, `storyArc`, slide order and slide content are all byte-identical on the default/disabled path.
- The additive context is computed **after** the arc is fixed, so it structurally cannot feed beat selection, ordering, focal-beat choice or rhythm — proven by a test asserting the beats (`to_dict`), `archetype`, `thesis_headline` and `node_ids` are identical with and without an enabled adapter, and a second test asserting a live deck's slide order and `storyArc` are identical with vs without the adapter.
- **Traceability preserved:** when present, every element of `businessContext` carries the adapter's lineage (`knowledgePack`, KPI, relationships, business events, confidence) — a test asserts each resolved KPI, relationship and business event carries `lineage.knowledgePack == "generic/crm"`, and that the attached context equals the adapter's own projection (no re-derivation).

---

## 4. Validation & Regression

- **13/13** new `test_storyplan_wiring_54e.py` tests pass, including:
  - no-adapter plan has **no** `businessContext` key and the exact original 5-key set;
  - disabled adapter plan **equals** no-adapter plan; a low-confidence adapter adds nothing;
  - enabled adapter changes **only** the additive key — every pre-existing field is identical;
  - beats, order, archetypes, focal points and node ids are **unchanged** with the adapter (no new arc, no re-ordering);
  - attached context is adapter-sourced and fully traced (pack/KPI/relationships/business events/confidence/lineage), and equals the adapter's own projection;
  - `apply_story_plan` stamps a **byte-identical** deck when disabled, and an identical slide order + `storyArc` when enabled (only the `storyPlan` block gains the additive key);
  - the wiring does **not** mutate the adapter or the context (fingerprints stable before/after);
  - `plan.py` imports no `enterprise_knowledge` / `context.models` (adapter-only);
  - the existing public call signature still works.
- **StoryPlan** suites (`test_presentation_planner.py`, `test_presentation_wire.py`) pass unchanged.
- **Phase 54A / 54B / 54C / 54D** suites pass unchanged.
- **StoryPlan, presentation/wire, decision, governance, narrative, dashboard, memo and golden** suites pass — only the pre-existing `test_chinook_end_to_end_honest_narrative` shows in that slice (a standing baseline failure, unrelated to this wiring).
- **Full backend regression: standing baseline held** — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`). Every StoryPlan, governance, narrative, decision, dashboard, presentation, memo and golden output is byte-identical, because the default path emits the identical plan dict.

---

## 5. Performance

The wiring adds **one branch** on the default path (`adapter is None → return None`) — effectively zero cost, no allocation, no context build. When an available adapter is supplied, the additive projection is the Phase-54B cost already measured (~0.2 ms), incurred only under the flag.

---

## 6. Future Work

1. **Wire the call site** (later phase): pass an available adapter into `plan_story` where a schema/context is in scope, behind the flag, with its own byte-identical proof before enabling.
2. **Route the traceability into Explainability** — surface `businessContext.explainability` so a deck's persuasive arc is explainable from the pack/KPI/relationship/event it stands on.
3. **Complete the pattern** — Dashboard and Memo are the remaining consumers for the same adapter-only, flag-gated, additive-traceability wiring in subsequent 54x phases.

---

## 7. Success Criteria — met

- ✅ StoryPlan wired to the Business Context via the existing adapter (optional `adapter` param + adapter-only consumption).
- ✅ Byte-identical outputs (default/disabled path; plan, deck stamping, goldens + full regression held).
- ✅ Zero regressions; no EKL / parser / governance / narrative / dashboard / presentation / memo changes.
- ✅ Adapter remains read-only and optional; disabled path identical.
- ✅ Slide ordering, StoryPlan logic, focal-beat selection unchanged; no new story arcs generated (only business context exposed).
- ✅ Lineage, confidence, pack, KPI, relationships and business events preserved; public APIs unchanged.

Stopped after successful integration, as instructed.
