# Phase 54H — Runtime Activation & Integration Audit

**Type:** runtime activation (feature-flagged, additive) · **Date:** 2026-07-06 · **Status:** complete, flag-OFF byte-identical

Phases 54A–54G built the Business Context layer, the read-only Narrative Adapter, and wired all five consumers (Narrative, Decision, StoryPlan, Dashboard, Memo) to accept an optional adapter — but **no live call site passed one**, so the whole pipeline was dormant. Phase 54H **activates it in the production runtime**: the Studio orchestrator now builds **one** adapter per session and propagates that **same read-only instance** to every wired consumer, entirely behind the `EKL_NARRATIVE_ADAPTER` flag.

> Flag OFF (default) → byte-identical runtime. Flag ON → only additive `businessContext` traceability. No EKL / parser / governance / StoryPlan-logic / narrative-wording / decision / dashboard / memo changes.

---

## 1. Runtime call graph

The Studio PACKAGE flow (`studio_session/orchestrator.py`) is where all five consumers converge — it is the only path that builds dashboard + presentation + memo from one shared intelligence and runs the narrative/decision/storyplan stack. Activation touches exactly that convergence point.

```
apply_message (one turn)
  └─ _route → PACKAGE
       ├─ _generate(surface="dashboard")  ─┐
       ├─ _generate(surface="presentation")├─ each calls _session_adapter(session)  ← ONE adapter
       ├─ _generate(surface="memo")        ─┘
       │      • build_query_dashboard(..., adapter=A)      [54F]
       │      • build_executive_memo(...,  adapter=A)      [54G]
       └─ _inject_entity_intelligence(session, created)
              A = _session_adapter(session)                 (same cached instance)
              • build_narrative_authority(rc, ..., adapter=A)   [54C]
              • build_decision_package(..., adapter=A)          [54D]
              • plan_story(graph, thesis, adapter=A)            [54E]
```

`_session_adapter(session)` returns the one cached adapter; the first call builds it via
`_build_session_adapter`, every later call (across surfaces **and** turns) returns the same object.

---

## 2. Context lifecycle

- **Built once, lazily, per session.** `_build_session_adapter` resolves the domain from the session's **stable** schema — `[m.name for m in model.all_measures()] + [d.name for d in model.all_dimensions()]` plus entity tables — and calls `narrative_adapter_for(columns, tables=…, org="generic")`, honouring the `EKL_NARRATIVE_ADAPTER` flag (no `force_enabled`).
- **Cached on the session.** A new excluded field `StudioSession.narrative_adapter: Any | None = Field(default=None, exclude=True)` holds it. Because `narrative_adapter_for` **never returns `None`** (it returns a disabled adapter when off), a cached `None` unambiguously means "not built yet" — so the cache builds exactly once and the same instance is reused. The field is `exclude=True`, so no client projection, dump or persisted schema changes.
- **Stable across turns.** The domain depends only on the schema (not on the turn's focus), so caching across turns is correct and strictly cheaper.
- **Read-only.** Consumers only *read* adapter interfaces; a test asserts the adapter/context fingerprints are unchanged after use (54B–54G). Nothing writes back.
- **Never fatal.** Any error in the build degrades to `disabled_adapter()` (inert), so activation can never break a generation turn.

---

## 3. Adapter flow & the flag

`narrative_adapter_for(..., force_enabled=None)` consults `adapter_enabled()` (the `EKL_NARRATIVE_ADAPTER` env gate):

- **Flag OFF (default):** returns an inert `disabled_adapter()` **without building a Business Context** — zero cost. Every consumer's `_business_context_from_adapter` short-circuits on `is_available == False` → returns `None` → the additive key is omitted → **byte-identical** dashboard / memo / narrative / decision / storyplan output.
- **Flag ON + schema resolves confidently:** the adapter is available; each consumer attaches only its additive `businessContext` projection (pack + confidence + KPIs + rules + relationships + lineage). The verdict/score/ordering/wording of every consumer is unchanged (proven additive in 54C–54G).
- **Flag ON + schema does not resolve confidently:** `is_available` is False → identical to flag OFF.

The adapter is the *sole* channel; no consumer reaches past it, and `orchestrator.py` imports only `narrative_adapter_for` / `disabled_adapter` from the additive `enterprise_knowledge.context` subpackage — **no EKL/pack/resolver code was touched**.

---

## 4. Files changed (activation only)

| File | Change |
|---|---|
| `studio_session/models.py` | **+1 excluded field** `narrative_adapter` (default `None`, `exclude=True`) — no serialization change |
| `studio_session/orchestrator.py` | **+2 helpers** (`_build_session_adapter`, `_session_adapter`) and **5 call-site args** (`adapter=A` on dashboard, memo, narrative, decision, storyplan). No logic reordered; the adapter is fetched once and threaded. |
| `tests/test_runtime_activation_54h.py` | **new** — 7 end-to-end activation tests |

No consumer builder, no governance, no parser, no EKL, no StoryPlan logic, no narrative wording, no decision scoring, no dashboard/memo content was modified — those were wired (with an optional param) in 54C–54G and are only *invoked* here.

---

## 5. Verification (all met)

- ✅ **Business Context built exactly once.** A spy on `_build_session_adapter` records **1** call across a full PACKAGE (3 surfaces + narrative + decision + storyplan), and **1** call across two separate turns in a session.
- ✅ **Same instance propagated.** `_session_adapter(s)` returns the identical object on repeated calls and `s.narrative_adapter is` that object.
- ✅ **Flag OFF → byte-identical.** A full real (SQLite-backed) PACKAGE with the flag off carries **no** `businessContext` anywhere in any surface (recursive scan); the adapter is inert (`is_available False`).
- ✅ **Flag ON → additive only.** Over a CRM schema with the flag on, the adapter resolves `domain == "crm"` (`lineage.knowledgePack == "generic/crm"`); the package still builds and the dashboard/memo carry a `businessContext` whose `source == "narrative_adapter"`, while the standard structure (`dashboardId`, `widgets`, `sections`, `layouts`) is intact — additive, not destructive.
- ✅ **No scoring / recommendation / layout / narrative changes.** Guaranteed by construction (each consumer computes its result *before* consulting the adapter; the context is attached after) and by the 54C–54G additive-only tests; the flag-OFF full regression is byte-identical.

---

## 6. Performance & Memory

- **Flag OFF:** the added work per request is one `default_engine.get_bundle(config).model` read (already cached in the flow) plus `disabled_adapter()` (a two-field object). **No Business Context is built** — effectively zero cost and zero extra allocation. Cached after the first call, so subsequent surfaces/turns pay nothing.
- **Flag ON:** one Business Context build per session (the Phase-54A cost, ~3 ms, ~90 KB) plus one adapter projection (~0.2 ms) — incurred **once**, not per surface. Memory: one immutable context + one adapter retained on the session (excluded from all client payloads), released with the session.
- **De-duplication:** before 54H there was *no* context construction at all in the runtime; 54H introduces exactly one per session and shares it — there is no duplicate construction to remove (the design prevents it by caching on first use).

---

## 7. Regression

- **7/7** new `test_runtime_activation_54h.py` end-to-end tests pass (real SQLite studio runs).
- **Studio, governance, narrative, decision, storyplan, dashboard, memo, presentation/wire, golden and 54x** suites pass — only the pre-existing `test_chinook_end_to_end_honest_narrative` appears in that slice (a standing baseline failure, unrelated to activation).
- **Full backend regression: standing baseline held** — only the 3 pre-existing, knowledge-unrelated failures (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`). With the flag off (the default the whole suite runs under), every surface is byte-identical — the activation is inert until explicitly enabled.

---

## 8. Remaining gaps

1. **Direct single-surface API endpoints** (`api/dashboard.py`, direct `build_executive_memo` / one-shot `/api/generate/presentation`) do not build an adapter — they call the builders without one, so they remain flag-OFF/byte-identical. They each surface only one consumer, so there is no "one context, many consumers" win to activate there; wiring them is optional and deferred.
2. **Explainability surface.** `businessContext.explainability` is now produced (flag ON) but not yet routed into a dedicated Explainability panel — the natural next phase.
3. **Enablement rollout.** The flag is OFF in production. Turning it ON should be staged with its own byte-diff capture (only `businessContext` keys should appear) before it is defaulted on.
4. **Adapter cache invalidation.** The session cache assumes a fixed connection/schema per session (true today). If a session ever re-points to a different source mid-life, the cache would need clearing — not a concern in the current model.

---

## 9. Success Criteria — met

- ✅ Business Context pipeline activated in the production runtime (Studio orchestrator).
- ✅ One Business Context / adapter built once per request and the **same instance** passed to Narrative, Decision, StoryPlan, Dashboard and Memo.
- ✅ Adapter stays read-only; feature flag retained.
- ✅ Flag OFF → byte-identical runtime (full regression held; no `businessContext` anywhere).
- ✅ Flag ON → only additive `businessContext` propagation (package still builds; structure intact).
- ✅ No scoring, recommendation, layout or narrative changes.

Stopped after successful activation and validation, as instructed.
