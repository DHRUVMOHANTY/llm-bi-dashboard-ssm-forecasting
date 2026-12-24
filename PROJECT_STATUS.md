# Project Status

> AI-native business-intelligence & presentation platform: dataset → semantic model →
> deterministic reasoning → governed dashboard / deck / memo → SSM forecasting → PPT/PDF export.
>
> **Legend:** ✅ code-verified this session · 📓 from phase history (not re-verified this session)

Last reviewed: 2026-07-01. **Scope note (added 2026-07-22):** §1–§5 below are a snapshot as of
Phase 50 and were not re-verified in this pass — for anything from Phase 51 onward, read
`SYSTEM_ARCHITECTURE_V2.md` (architecture baseline through Phase 54I) and `PROJECT_HANDOVER.md`
(chronological work log, current through today). §6 "Known open threads" *was* spot-checked
against the current codebase on 2026-07-22 and corrected where it had gone stale — see the notes
inline.

---

## 1. Runtime architecture ✅

Five Docker services (`docker-compose.yml`), all under `services/`. The root-level
`frontend/`, `forecasting/`, `transformer/` directories are empty stubs — live code is in `services/`.

| Service | Port | Role | Stack |
|---|---|---|---|
| **backend** | 8000 | Orchestration + all BI reasoning | FastAPI (Python) |
| **frontend** | 3000 | Dashboard / deck / memo renderers | Next.js 14, React, TS, Tailwind, ECharts, Zustand |
| **transformer** | 8001 | LLM copywriting (narrative wording only) | PyTorch + HuggingFace, GPU |
| **forecasting** | 8002 | SSM forecasting | PyTorch + Mamba SSM, GPU |
| **postgres** | 5432 | Relational data | postgres:15-alpine |
| **redis** | 6379 | Cache | redis:7-alpine |

**Core invariants** (hold across the codebase): additive & deterministic reasoning; single source
of truth (no parallel truth systems); the LLM is a **copywriter only** — all figures come from the
deterministic Python stack; renderers are logic-free; the governance gate is fail-closed.

---

## 2. Backend reasoning pipeline ✅

~90 Python packages in `services/backend/`. Broad flow:

**Ingest → Semantic model → Analysis → Narrative → Governance → Artifacts**

- **Connectors & schema:** `data_connectors`, `schema_discovery`, `schema_engine`,
  `relationship_engine`, `semantic_model`, `metric_engine`, `query_planner`,
  `runtime_query_engine`, `analytics_cache`
- **Understanding:** `semantic_enrichment`, `metric_intelligence`, `grain_intelligence`,
  `time_intelligence`, `entity_intelligence`, `drill_intelligence`,
  `enterprise_knowledge`, `knowledge_acquisition`
- **Reasoning:** `analysis_planner`, `driver_engine`, `risk_engine`, `decision_intelligence`,
  `evidence_graph`, `outcome_modeling`, `execution_intelligence`, `strategic_intelligence`
- **Narrative:** `narrative_graph`, `insight_graph`, `presentation_planner`,
  `executive_narrative`, `executive_narrator`, `analyst_voice`, `enterprise_narrative`,
  `canonical_facts`, `fact_registry`
- **Governance:** `governance_gate` (single fail-closed enforcement layer)
- **Artifact builders:** `query_dashboard`, `dashboard_intelligence`, `query_presentation`,
  `memo_engine`, `schema_assembler`, `studio_*`
- **Orchestration clients:** `orchestration/transformer_client.py`, `orchestration/forecasting_client.py`

**API routes** (`services/backend/api/`): `datasets`, `connectors`, `dashboard`,
`presentations`, `memos`, `forecast`, `forecasting`, `generate`, `analysis`,
`studio`, `studio_semantic`, `studio_session`, `workspace`.

---

## 3. Frontend ✅

Schema-driven renderers — no business logic:

- `dashboard_v2/` — renderer, widgets, charts, filters, forecasting, layouts, drill,
  surface_editor, runtime, store, themes
- `presentation_engine_v2/` — slides, storytelling, design_system, visual_cognition,
  chart_storytelling, export, surface_editor, backgrounds, animations, themes
- `memo_engine/`, `communication_studio/`
- `shared/` — aurora, theme_engine, decision, governance, story, ui, hooks, schema_types
- `app/` routes: `page.tsx` (landing), `dashboard`, `presentation(s)`, `memo`, `studio`,
  `data`, `datasets`, `workspace`, `aurora`, `api`

---

## 4. Two presentation-generation paths ✅ (important)

There are **two independent presentation generators** that diverge below the semantic parse:

### A. Studio PACKAGE path — full intelligence stack
`api/studio*` → `studio_session/orchestrator.py`. This is the **only** caller of the
Phase 44/45/46 narrative stack. It runs (all in the live flow, guarded only by error-safety
try/except — not feature flags):
- Phase 44 `inject_layout_slides` (Risk / Comparison / Opportunity)
- Phase 45 `compose_thesis` (canonical executive thesis, stamped after governance gate)
- **Phase 46 `plan_story` → `inject_focal_beats` → `apply_story_plan`** — the StoryPlan
  owns the deck's persuasive order + focal Big Number (number-safe: reorder + tag only)
- Governance-gate reconciliation as the final word on screen text

### B. One-shot path — older skeleton-plus-LLM pipeline
`POST /api/generate/presentation` → `schema_assembler/pipeline.py::generate_presentation_from_df`:
`run_semantic_parse` → `build_presentation_skeleton` → transformer health check →
`build_prompts` / `_fire_prompts` / `slot_presentation_text` → `repair_presentation`.

**This path does NOT call `plan_story()`, `apply_story_plan()`, or `inject_focal_beats()`** —
and, more broadly, reaches none of the Phase 44/45/36–39 narrative-unification or
governance-reconciliation logic. The two pipelines share nothing below `run_semantic_parse`.

**Assessment:** implementation gap (the newer intelligence was wired only into
`studio_session`), not an intentional suppression — there is no flag/guard/comment in
`generate.py` or `pipeline.py` documenting an exclusion.

---

## 5. Completed phases

Foundation phases 4–43 are complete 📓 (infra/CUDA, FastAPI + SSM + LLM, theme engine,
dashboard/presentation renderers, cognition modes, runtime filtering & forecasting,
visual/design intelligence, Communication Studio, semantic data layer, grain-aware exec
dashboards, decision/evidence/outcome/execution stack, canonical facts, governance gate,
semantic enrichment).

Recent arc:

| Phase | Name | Status |
|---|---|---|
| 44 | Generalization Unlock (measure-rescue, FK inference, perf) | 📓 complete |
| 45 | Executive Thesis (canonical governed spine) | 📓 complete |
| 45C | Executive Narrator (human re-voicing, gated) | 📓 complete |
| 46 | Presentation Planner / StoryPlan | ✅ **built AND wired** into the studio PACKAGE path (not the one-shot path — see §4) |
| 47 + Aurora | Presentation-layer redesign (DS V4/V5, teal, mono numerics) | 📓 complete |
| 48 | Enterprise Knowledge Layer (`enterprise_knowledge/`) | 📓 complete (48B infra → 48C wired live → 48D authoring) |
| 49 | EKL Evaluation Framework (`enterprise_knowledge/evaluation/`) | 📓 complete |
| 50 | Knowledge Acquisition Engine (`knowledge_acquisition/`) | 📓 complete |

Test baseline 📓: ~1189 passed / 3 failed (the 3 are pre-existing and unrelated). Not
re-run this session.

---

## 5.5. Current status addendum (added 2026-07-22, kept brief — full detail in `PROJECT_HANDOVER.md`)

- **Completed milestones since this file's last full review:** Phase 51–58C Enterprise Knowledge
  Layer build-out (18 authored packs), Phase 59A Canonical Analysis, Phase 60–62 Executive UX/
  narrative work, Phase 65A/65B domain & business reasoning, Phase 66A/66B QA & plausibility
  engines, Phase 67A metric intelligence, Phase 69 EBRE, Phase 70/71 evaluation & root-cause
  engines, RC1/v1.0.0 stabilization, Analytics Quality Sprint 1/2, Full Package vs. Single Artifact
  Audit, Dashboard UX Sprint (Smart KPI/Chart Picker) + its integration-bug fix.
- **Current maturity:** high on analytics/architecture; the platform has been through 70+ phases
  of hardening. See `SYSTEM_ARCHITECTURE_V2.md` §0 for a pointer map of everything added since its
  own Phase 54I baseline.
- **Production readiness:** v1.0.0 (Release Candidate) — see `VERSION.md`.
- **Sprint status:** Analytics Quality Sprint 1 (semantic integrity) complete; Sprint 2 not yet
  scoped/started.
- **Current open work:** see `PROJECT_HANDOVER.md` → Open Items (Forecast Transparency, Story
  Thesis Canonicalization, Governance Policy Decision, Package Repair Symmetry, Analytics Quality
  Sprint 2). KPI Picker Integration — the one item that *was* open — is resolved as of this
  session.
- **Next milestones:** `PROJECT_HANDOVER.md` → Recommended Next Priorities, in order: Story Thesis
  canonicalization, Governance Policy RFC, Forecast Transparency, Analytics Quality Sprint 2.

---

## 6. Known open threads

- **One-shot `/api/generate/presentation` bypasses the StoryPlan** and the whole narrative/
  governance stack ✅ (see §4) — not re-verified 2026-07-22, carried forward as still the clearest
  architectural gap unless someone has since wired it.
- Phase 46 StoryPlan not confirmed on any path other than the studio PACKAGE flow.
- ~~EKL embeddings still on `NullEmbeddingProvider`~~ — **stale, corrected 2026-07-22.**
  `enterprise_knowledge/embedding.py` now has a `RealEmbeddingProvider` (sentence-transformer
  backed, Phase 53) that `default_provider()` uses whenever the model loads successfully, falling
  back to `NullEmbeddingProvider` only if `sentence-transformers` isn't installed.
- ~~No real HPCL knowledge packs authored yet~~ — **stale, corrected 2026-07-22.** 18 packs are
  authored and on disk under `services/backend/knowledge/organizations/generic/` — 11 HPCL-specific
  (`hpcl_refinery`, `hpcl_pipeline`, `hpcl_lpg`, `hpcl_aviation`, `hpcl_asset_mgmt`,
  `hpcl_supply_chain`, `hpcl_procurement`, `hpcl_esg_hse`, `hpcl_finance`, `hpcl_retail`,
  `hpcl_terminal`) plus 7 industry-generic (`crm`, `hr`, `logistics`, `manufacturing`,
  `marketing`, `retail`, `saas`). Authoring history for each is in `docs/archive/INDEX.md` group 3.
- EKL telemetry (A3) and staging (A4) deferred 📓 — not re-verified 2026-07-22.
- `architecture/PROJECT_STATE.MD` is superseded by this file (stub pointer only);
  `schemas/architecture.md` remains the frozen high-level contract. This file (`PROJECT_STATUS.md`)
  is itself superseded for anything past Phase 50 — see the scope note at the top.
- For everything completed since this file's last full review (2026-07-01), see the dated work
  log in `PROJECT_HANDOVER.md`, and for currently-open defects (as opposed to architectural
  threads) see `KNOWN_ISSUES.md`.
