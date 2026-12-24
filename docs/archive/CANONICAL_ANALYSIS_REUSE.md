# Canonical Analysis Reuse — Ownership Diagram

Companion to [PACKAGE_CONSISTENCY_AUDIT.md](PACKAGE_CONSISTENCY_AUDIT.md). Answers the mission's
Step 6 and Step 8: how many times is the Canonical Analysis built, and who consumes it read-only
versus who recomputes something of their own.

## Ownership diagram

```
User Request ("build a dashboard" | "build a memo" | "build a presentation" | "full package")
        │
        ▼
studio_dialogue.classify()  →  ActionKind.GENERATE(surface=X)  or  ActionKind.PACKAGE
        │
        ▼
studio_session/orchestrator.py :: _build_canonical_analysis(session)
        │   Built EXACTLY ONCE per action — GENERATE and PACKAGE call this same function,
        │   each action gets its own single call, never more.
        │
        │   Phase 28 bundle+plan+forecasts+findings+ranking
        │        └─▶ Phase 66B business_plausibility.validate()      (sanitizes bundle.figures)
        │              └─▶ Phase 69 executive_business_reasoning.reason()
        │                    └─▶ Phase 35 entity_intelligence.analyze_root_cause()
        │                          └─▶ Phase 36 executive_narrative.build_narrative_authority()
        │                                └─▶ Phase 37 decision_intelligence.build_decision_package()
        │                                      ├─▶ Phase 37.5 evidence_graph.build_evidence_graph()
        │                                      ├─▶ Phase 38 outcome_modeling.build_scenarios()
        │                                      └─▶ Phase 39 execution_intelligence.build_execution_plan()
        │
        ▼
CanonicalExecutiveAnalysis  (session.canonical_analysis = ca)
        │
        │  ═══════════════════ THE ONLY BRANCH POINT ═══════════════════
        │
   ┌────┴──────────────────────────────┬───────────────────────────────────┐
   │ GENERATE (single surface)          │ PACKAGE (Full Package)             │
   ▼                                    ▼                                    │
_generate(session, canonical=ca)   for surface in (dashboard, presentation, memo):
   → ONE schema, built from `ca`        _generate(session, canonical=ca)  → THREE schemas,
                                          ALL from the SAME `ca` object — never rebuilt per surface
   │                                    │
   ▼                                    ▼
_run_single_surface_pipeline           verify_consistency(session)              ⟵ PACKAGE-ONLY
   created = [that 1 artifact]         verify_rendered_consistency(session)     ⟵ PACKAGE-ONLY, REPAIRS drift
                                        verify_session_forecast_consistency()    ⟵ PACKAGE-ONLY, diagnostic
                                        _verify_no_contamination(session, created) ⟵ PACKAGE-ONLY, diagnostic
   │                                    │
   └────────────────┬───────────────────┘
                     ▼
        _inject_from_canonical(session, created, ca)
             stamps root-cause / narrative authority / decision package / evidence graph /
             outcome model / execution plan onto whichever surfaces are in `created`
             (1 surface for GENERATE, 3 for PACKAGE) — READ-ONLY consumption of `ca`, nothing
             here re-derives an intelligence object; it only assembles/formats what `ca` already
             computed. Also computes + caches `ca.story_thesis` HERE, from
             `source = pres or dash or memo` (whichever of the `created` surfaces exists,
             presentation preferred) — the one place a MODE-DEPENDENT choice is made.
                     │
                     ▼
        _run_governance_gate(session, created)
             by_kind = {kind: schema for kind in created}
             — 1 entry for GENERATE, 3 entries for PACKAGE.
             enforce_governance() computes ONE verdict over `by_kind` and STAMPS IT ONTO EVERY
             SURFACE IN by_kind (governance_gate/gate.py:707-708) — this is the contagion
             mechanism: a contradiction native to ONE surface quarantines ALL surfaces sharing
             that `by_kind` call.
                     │
                     ▼
        _stamp_story_thesis → _narrate_surfaces → _final_render_cleanup →
        _stamp_explainability_all → _repersist_gated
             (wording/cleanup only; never re-derives an intelligence object)
```

## Where analytics ARE recomputed (highlighted)

Every box in the diagram above is a **read-only consumer** of `ca` — except for one class of
exception, called out explicitly:

1. **`enterprise_narrative/executive_insight.py`** (inside each surface's own build, i.e. inside
   `_generate()` → `build_query_dashboard` / `build_executive_memo` / `build_query_presentation`,
   BEFORE `ca` injection even runs) — each surface independently recomputes a magnitude/YoY figure
   per `finding` and compares it to the canonical Figure Registry. This is the one place in the
   whole pipeline where a surface-local computation can disagree with the canonical analysis. It
   is instrumented and self-healing (canonical wins, `canonical_facts.record_violation` logs the
   disagreement) — but the log entry itself becomes an input to the governance gate later.
2. **The Story Thesis** (`ca.story_thesis`, computed inside `_inject_from_canonical`) is the only
   field of `CanonicalExecutiveAnalysis` that is NOT computed inside `_build_canonical_analysis`
   itself — by design (its docstring: "require a surface schema… computed lazily during
   `_inject_from_canonical`"). Because it is lazily computed from `created` (the surfaces this
   specific action is building), its inputs are mode-dependent: GENERATE(dashboard) computes it
   from the dashboard's own decisionLayer; PACKAGE computes it from the presentation's (preferred
   in the `pres or dash or memo` fallback chain, and always present in a package). This is the
   direct cause of Finding 4 in the main audit.

Every other engine in the diagram (`business_plausibility`, `executive_business_reasoning`,
`entity_intelligence`, `executive_narrative`, `decision_intelligence`, `evidence_graph`,
`outcome_modeling`, `execution_intelligence`) runs exactly once per action, inside
`_build_canonical_analysis`, and is never called a second time for the same action regardless of
how many surfaces are being produced.

## Execution count, measured

| Mode | `_build_canonical_analysis()` calls | `_generate()` calls | `_run_governance_gate()` calls | surfaces per governance call |
|---|---|---|---|---|
| GENERATE (dashboard only) | 1 | 1 | 1 | 1 |
| GENERATE (memo only) | 1 | 1 | 1 | 1 |
| GENERATE (presentation only) | 1 | 1 | 1 | 1 |
| PACKAGE (full package) | **1** | 3 | 1 | **3** |

Full Package: **one** Canonical Analysis, **three** schemas built from it, **one** governance
pass evaluated jointly over all three. This is the architecturally-intended shape and matches
what Phase 59A's own docstring claims. The audit confirms it holds in practice (identical `ca`
fields measured live, Section A of ANALYTICS_DIFFERENCE_MATRIX.md).

## What is NOT cached: across separate actions

`ca` lives on `session.canonical_analysis` and is overwritten by the next `_build_canonical_analysis`
call — there is no cross-action cache. Three separate GENERATE turns (dashboard, then memo, then
presentation) in the same or different sessions call `_build_canonical_analysis()` three
independent times. On this dataset every deterministic field came back identical across three
independent builds (see Section A of the difference matrix) — but that is a consequence of the
pipeline being deterministic top-to-bottom (seeded forecasting, no LLM calls, no wall-clock
dependence), not of any caching or reuse guarantee. Nothing in the code path prevents three
independent single-surface actions from producing three different `ca` objects if any upstream
step were ever made non-deterministic.
