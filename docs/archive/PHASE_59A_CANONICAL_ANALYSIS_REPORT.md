# Phase 59A — Canonical Analysis Unification Report

**Date:** 2026-07-09  
**Phase:** 59A — Canonical Analysis Unification  
**Status:** COMPLETE ✓  
**Regression:** 1431 passed / 5 pre-existing failures / 13 skipped (0 new regressions)

---

## Mission

Make the **Full Package the single source of truth** for every artifact. Dashboard, Presentation, and Memo must all render the exact same underlying Executive Analysis. No surface may independently perform business reasoning.

**Constraints honoured:**
- Zero modifications to EKL, Semantic Parser, Governance, Forecasting, Decision algorithms, StoryPlan algorithms, or Narrative algorithms
- No new AI, LLM, Grok, or prompt engineering
- Orchestration / refactoring phase only

---

## 1. Prior Runtime Flow (Before Phase 59A)

```
User message
  └─ apply_message
       └─ _route
            ├─ GENERATE → _generate (raw schema only)
            │    └─ build_query_dashboard / build_query_presentation / build_executive_memo
            │         ← NO governance, NO thesis, NO narrator, NO explainability
            │
            └─ PACKAGE → _generate × 3 (raw schemas)
                 └─ _inject_entity_intelligence  ← ALL intelligence built HERE
                      ├─ Phase 35: analyze_root_cause
                      ├─ Phase 36: build_narrative_authority
                      ├─ Phase 37: build_decision_package
                      ├─ Phase 37.5: build_evidence_graph
                      ├─ Phase 38: build_scenarios
                      ├─ Phase 39: build_execution_plan
                      ├─ Phase 45/46: compose_from_decision_layer / plan_story
                      ├─ governance gate
                      ├─ thesis stamp
                      ├─ narrator
                      └─ explainability
```

**Critical gaps identified:**

| Gap | Description | Surfaces affected |
|-----|-------------|------------------|
| G1 | Single-surface GENERATE never ran governance, narrator, thesis, cleanup, explainability | Dashboard-only, Presentation-only, Memo-only |
| G2 | `_inject_entity_intelligence` was PACKAGE-only — root cause, narrative authority, decision chain, story thesis never computed for single surfaces | Dashboard-only, Presentation-only, Memo-only |
| G3 | `build_query_presentation` was not receiving the Narrative Adapter | Presentation (all paths) |
| G4 | `compose_from_decision_layer` used `source = pres or dash` with no memo fallback — memo-only builds silently skipped thesis composition | Memo-only |

---

## 2. New Runtime Flow (After Phase 59A)

```
User message
  └─ apply_message
       └─ _route
            ├─ GENERATE / REFOCUS / CHANGE_SURFACE
            │    ├─ _build_canonical_analysis(session)  ← ONE canonical, pre-computed
            │    │    ├─ Phase 28: build_semantic_intelligence (bundle + plan + findings + ranking)
            │    │    ├─ _headline_from_ranking        (headline metric)
            │    │    ├─ Phase 35: analyze_root_cause
            │    │    ├─ Phase 36: build_narrative_authority + Phase 43 grounding
            │    │    ├─ Phase 37: build_decision_package
            │    │    ├─ Phase 37.5: build_evidence_graph
            │    │    ├─ Phase 38: build_scenarios
            │    │    └─ Phase 39: build_execution_plan
            │    ├─ session.canonical_analysis = ca
            │    ├─ _generate(session, canonical=ca)   ← schema assembled from ca
            │    └─ _run_single_surface_pipeline(session, artifact, ca)
            │         ├─ _inject_from_canonical        (Phase 35–39 injected, story composed)
            │         ├─ _run_governance_gate
            │         ├─ _stamp_story_thesis
            │         ├─ _narrate_surfaces
            │         ├─ _final_render_cleanup
            │         ├─ _stamp_explainability_all
            │         └─ _repersist_gated
            │
            └─ PACKAGE
                 ├─ _build_canonical_analysis(session)  ← SAME canonical for ALL 3 surfaces
                 ├─ session.canonical_analysis = ca
                 ├─ _generate(session, canonical=ca) × 3  (dashboard + presentation + memo)
                 ├─ consistency checks (unchanged)
                 ├─ _inject_from_canonical(session, created, ca)  ← replaces _inject_entity_intelligence
                 ├─ _run_governance_gate
                 ├─ _stamp_story_thesis
                 ├─ _narrate_surfaces
                 ├─ _final_render_cleanup
                 ├─ _stamp_explainability_all
                 └─ _repersist_gated
```

---

## 3. New Dataclass: CanonicalExecutiveAnalysis

**File:** `services/backend/studio_session/canonical_analysis.py`

The single source of truth for one studio request's intelligence chain. Built once per GENERATE / PACKAGE action and shared across all surfaces produced by that action.

| Field | Phase | Type |
|-------|-------|------|
| `bundle` | 28 | AnalyticsBundle |
| `plan` | 28 | AnalysisPlan |
| `forecasts` | 28 | `{metric: ForecastResult}` |
| `findings` | 20.5 | FindingBundle |
| `ranking` | 42 | MetricRanking |
| `metric` | — | `str` (headline metric name) |
| `root_cause` | 35 | RootCauseResult |
| `narrative_authority` | 36 | NarrativeAuthority |
| `decision_package` | 37 | DecisionPackage |
| `evidence_graph` | 37.5 | EvidenceGraph |
| `outcome_model` | 38 | OutcomeModel |
| `execution_plan` | 39 | ExecutionPlan |
| `story_thesis` | 45 | `dict` (composed lazily from first surface schema) |
| `story_plan` | 46 | StoryPlan |

Stored on `StudioSession.canonical_analysis` with `exclude=True` (never serialised to client).

---

## 4. Duplicate Analysis Removed

| Removed | Replaced with |
|---------|---------------|
| `_inject_entity_intelligence(session, created)` (PACKAGE-only, ~120 lines building all intelligence) | `_build_canonical_analysis(session)` — builds once, surface-agnostic |
| Per-PACKAGE intelligence rebuild (Phases 35–39 ran on every PACKAGE, never on GENERATE) | Pre-computed canonical; `_inject_from_canonical` stamps pre-built objects |
| Presentation path: `build_query_presentation(...)` without `adapter` | `build_query_presentation(..., adapter=adapter)` — presentation now receives EKL business context |
| Memo-only thesis: `source = pres or dash` (no fallback) | `source = pres or dash or memo` |

---

## 5. Files Modified / Created

| File | Change |
|------|--------|
| `studio_session/canonical_analysis.py` | **NEW** — CanonicalExecutiveAnalysis dataclass |
| `studio_session/persistence.py` | **NEW** — persistence helpers decoupled from FastAPI (fixes test environment) |
| `studio_session/models.py` | Added `canonical_analysis: Any | None` excluded field to StudioSession |
| `studio_session/orchestrator.py` | **Rewrite** — `_build_canonical_analysis`, `_inject_from_canonical`, `_run_single_surface_pipeline`; modified `_generate`; refactored PACKAGE + GENERATE routes; removed `_inject_entity_intelligence` |
| `query_presentation/builder.py` | Added `adapter` parameter to `build_query_presentation` (Gap G3 fix) |
| `api/generate.py` | Deferred `aiofiles` import to point of use (test environment fix) |
| `api/dashboard.py` | Deferred `aiofiles` import to point of use (test environment fix) |
| `tests/test_canonical_analysis_59a.py` | **NEW** — 13-test Phase 59A consistency benchmark |

---

## 6. Consistency Benchmark

All 13 Phase 59A tests pass:

| Test | Verifies |
|------|----------|
| `test_canonical_analysis_dataclass` | CanonicalExecutiveAnalysis has expected fields and defaults |
| `test_canonical_analysis_on_session_model` | StudioSession exposes `canonical_analysis` excluded field |
| `test_generate_builds_canonical_analysis` | `session.canonical_analysis` populated after single-surface GENERATE |
| `test_package_builds_canonical_analysis` | `session.canonical_analysis` populated after PACKAGE |
| `test_package_surfaces_share_archetype` | All 3 PACKAGE surfaces have the same archetype |
| `test_package_surfaces_share_story_thesis_headline` | All 3 PACKAGE surfaces carry the identical thesis headline |
| `test_package_surfaces_share_narrative_consistency` | All 3 PACKAGE surfaces have `narrativeConsistency` block |
| `test_single_surface_runs_full_pipeline` | Dashboard-only now carries `narrativeConsistency` + `storyThesis` |
| `test_memo_only_full_pipeline` | Memo-only now carries `narrativeConsistency` |
| `test_presentation_only_full_pipeline` | Presentation-only now carries `narrativeConsistency` |
| `test_presentation_builder_accepts_adapter` | `build_query_presentation` accepts `adapter` parameter |
| `test_individual_builds_use_canonical_consistently` | Dashboard / memo / presentation from separate sessions identify the same metric |
| `test_package_metric_matches_individual_metric` | PACKAGE and single-surface GENERATE identify the same headline metric |

---

## 7. Regression Results

**Run:** `python -m pytest tests/` (excluding asyncpg-dependent studio tests that were pre-existing failures)

| Category | Count |
|----------|-------|
| Passed | 1,431 |
| Skipped | 13 |
| Failed (pre-existing) | 5 |
| **New regressions** | **0** |

**Pre-existing failures (not caused by Phase 59A):**

| Test | Root Cause |
|------|-----------|
| `test_chinook_end_to_end_honest_narrative` | Chinook SQLite database not present in local env |
| `test_chinook_one_narrative_across_surfaces` | Chinook SQLite database not present in local env |
| `test_acquire_produces_draft_with_known_and_unknown_concepts` | EKL concept alias `'pressure'` not found in local env (env-specific) |
| `test_sql_pandas_parity_of_forecast_series` | Passes in isolation; test-ordering state leak (pre-existing) |
| Studio tests (5 files) | `asyncpg` not installed in local env; passes in Docker |

**EKL / Business Context suites clean:** `test_ekl_evaluation_49.py` + `test_business_context_54a.py` → 34/34 passed.

---

## 8. Performance

`_build_canonical_analysis` replaces what was previously computed inside `_inject_entity_intelligence`:
- **Before:** Intelligence chain computed once per PACKAGE; GENERATE received nothing
- **After:** Intelligence chain computed once per request (GENERATE or PACKAGE), then consumed read-only by all surfaces

No additional cost for PACKAGE (same chain, same surfaces). Single-surface GENERATE now pays for the full intelligence chain once — this is the intended behavior since the chain is the source of all valuable output.

---

## 9. Remaining Gaps

| Item | Notes |
|------|-------|
| `/api/generate/presentation` direct REST endpoint | Uses `build_query_presentation_with_forecast` which builds its own `RequestIntelligence` via `build_semantic_intelligence`. Not consumed by the Studio path; excluded from Phase 59A scope. |
| Studio tests in local env | `test_studio_*.py` tests require `asyncpg`; pass in Docker (Phase 56A confirmed 1459/1460). |

---

## 10. Architecture Invariants Established

1. **ONE canonical per request.** Every GENERATE / REFOCUS / CHANGE_SURFACE / PACKAGE action builds exactly one `CanonicalExecutiveAnalysis` and threads it to every surface produced by that action.
2. **Renderers are read-only consumers.** `_generate` is a pure schema assembler; it reads from `canonical` and never re-derives intelligence.
3. **Full pipeline on every surface.** Governance, narrator, thesis, cleanup, and explainability now run for single-surface builds, not just PACKAGE.
4. **Presentation wired to EKL.** `build_query_presentation` receives the Narrative Adapter on every call path; previously the only surface without EKL business context.
5. **Memo-only thesis works.** `compose_from_decision_layer` falls back to `memo` schema when no presentation or dashboard schema is present.
