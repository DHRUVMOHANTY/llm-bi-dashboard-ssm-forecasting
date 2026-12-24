# Smart KPI Recommendation Panel — Regression Report

Note on filename: the mission asked for `REGRESSION_REPORT.md`. That name is already in
use — Production Integration's own regression report from earlier in this project,
cross-referenced by name from `PRODUCTION_INTEGRATION_REPORT.md`, `GO_NO_GO_DECISION.md`,
`SHADOW_RANKING_REPORT.md`, `SHADOW_SCORE_ANALYSIS.md`, and `SHADOW_VS_PRODUCTION.md`
(same collision Phase A hit and resolved the same way — see `PHASEA_REGRESSION_REPORT.md`'s
own note). Overwriting it would silently corrupt every one of those cross-references. This
file is named `SMART_PANEL_REGRESSION_REPORT.md` instead; `SMART_RECOMMENDATION_PANEL.md`,
`UX_FLOW.md`, and `CLICK_ACTIONS.md` all link to it by its actual name.

## What changed, file by file

**New, additive-only:**
- `services/backend/studio_session/recommendations.py`
- `services/backend/tests/test_studio_recommendations.py`
- `services/frontend/app/studio/chat/[id]/_components/RecommendationPanel.tsx`

**Edited — additive changes only, no existing logic removed or altered:**
- `services/backend/api/studio_session.py` — one new endpoint (`GET .../recommendations`)
  appended after `get_session`; nothing else in the file touched.
- `services/frontend/shared/utilities/connectors.ts` — new types + `studioApi.
  recommendations()` appended; every existing export unchanged.
- `services/frontend/app/studio/chat/[id]/_components/StudioCanvas.tsx` — the pre-first-turn
  branch of the existing `if (!active)` check now renders the panel instead of the static
  placeholder; the placeholder itself is preserved verbatim for the post-undo case.
- `services/frontend/app/studio/chat/[id]/_components/StudioComposer.tsx` — the flat
  vocabulary chip block is now conditional: grouped sections when panel data is available,
  the ORIGINAL flat block (byte-identical) when it isn't.
- `services/frontend/app/studio/chat/[id]/page.tsx` — one new `useEffect` fetching
  recommendations, two new props threaded to existing children.

**Not touched at all:** every file under `executive_metric_intelligence/`, `metric_
intelligence/`, `driver_engine/`, `risk_engine/`, `recommendation_engine/`, `evidence_
coverage/`, `decision_intelligence/`, `business_plausibility/`, `executive_business_
reasoning/` (except a NEW caller of its existing, unmodified `objective_engine.
executive_objectives`), `analytics_evaluation/`, `qa_engine/`, `query_dashboard/`, `query_
presentation/`, `schema_assembler/`, `studio_session/orchestrator.py`, `studio_dialogue/`.

## The mission's own success criterion: analytics outputs stay byte-identical

Proven directly, not just argued, by `test_click_composed_prompt_matches_typed_prompt_
byte_identical` (`tests/test_studio_recommendations.py`): two independent sessions on the
same source, one sending the panel's composed click-prompt, one sending the identical
string as if hand-typed — both go through the unmodified `apply_message` →
`_build_canonical_analysis` → `_generate` pipeline, and their resulting dashboard schemas
compare equal field-for-field (excluding `bundleId`/`generatedTimestamp`, which every
independent generation already varies by design — Phase 30.6's own per-session identity
stamp, not something this mission touches).

`test_recommendation_panel_never_generates_an_artifact` confirms the panel computation
itself never creates a session artifact, schema, or turn — it is a pure read.

## Live validation

Full backend pytest suite, run inside `aibi_backend` after all changes:

```
FAILED tests/test_dashboard_quality.py::test_northwind_quality_block
FAILED tests/test_executive_summary.py::test_northwind_executive_summary
FAILED tests/test_forecast_section.py::test_sql_pandas_parity_of_forecast_series
FAILED tests/test_forecast_section.py::test_northwind_forecast_coverage
```

The same 4 pre-existing `RuntimeError: There is no current event loop in thread
'MainThread'` failures every mission this project has reported as an accepted baseline (a
Northwind-specific `asyncio.get_event_loop()` test-helper issue in test code, unrelated to
anything this mission touched — none of the 4 failing tests import or exercise
`studio_session.recommendations`). **Zero new failures.** Plus 14 new tests added this
mission, all passing (`tests/test_studio_recommendations.py`).

Frontend: `npx tsc --noEmit` inside `aibi_frontend` shows pre-existing errors in
`mocks/index.ts`, `presentation_engine_v2/export/onScreenCapture.ts`, `shared/schema_types/
index.ts`, and `shared/theme_engine/registry.ts` — none in any file this mission touched
(`RecommendationPanel.tsx`, `StudioCanvas.tsx`, `StudioComposer.tsx`, `page.tsx`,
`connectors.ts` all type-check clean; confirmed by filtering the type-check output for those
filenames and getting zero matches).

## A design decision worth flagging explicitly, not silently making

`_adapter_for()` in `recommendations.py` uses `narrative_adapter_enabled()` — Phase A's own
scoped context manager — to temporarily turn ON the Phase 54B Narrative Adapter for the
duration of ONE panel computation, so Business Objectives and authored-KPI importance are
populated even though `EKL_NARRATIVE_ADAPTER` is off process-wide by default. This is a
genuinely new *runtime behavior* (the adapter resolves a real knowledge pack where it
otherwise wouldn't), so it is called out here rather than buried in the implementation
report:

- It cannot affect any OTHER request. The flag is process-global but scoped to a `with`
  block that starts and ends inside this one synchronous function call; Phase A's own tests
  (`test_nested_safe_inner_exit_does_not_clobber_outer`,
  `test_never_leaks_across_unrelated_calls`) already prove this pattern doesn't leak.
- It does not change what `qa_engine.runner.run_full` or `knowledge_audit.fallback_check`
  see when THEY use the same context manager — those are separate, independently-scoped
  `with` blocks.
- It does not change what a real GENERATE/PACKAGE turn's OWN adapter sees —
  `_build_session_adapter` in `orchestrator.py` builds its adapter via a plain
  `narrative_adapter_for(...)` call, NOT inside `narrative_adapter_enabled()`, so it
  continues to honor whatever `EKL_NARRATIVE_ADAPTER` is set to in the environment,
  unaffected by this panel's temporary, already-exited scope.
- Every reader of the adapter (`classify_metric`, `score_business_importance`,
  `executive_objectives`) already degrades gracefully to an adapter-unavailable result when
  disabled — turning it on here only adds authored enrichment on top of the same
  metric_intelligence-only ranking that would otherwise be used; it never removes or
  contradicts anything.

If this behavior is not wanted (e.g. a deployment wants the recommendation panel to reflect
exactly what an adapter-disabled GENERATE turn would show), it is a one-line change: drop
the `with narrative_adapter_enabled():` and call `narrative_adapter_for(...)` directly —
`_business_objectives()` and the importance-scoring `reasons` list would simply degrade to
their unauthored form (`pack_for(adapter)` returns `None`, `executive_objectives` returns
`[]`), which the panel already renders correctly (that section just doesn't appear).

## Addendum — second entry point (`/studio` compose screen)

Extended after the initial delivery once it became clear "whenever I use a dataset or
database in AI Studio" includes the AI Workspace compose screen (`app/studio/page.tsx`),
not only the conversational canvas. Additional files, same additive-only discipline:

- `services/backend/api/studio_session.py` — one more new endpoint, `POST /recommendations`
  (session-less; resolves a source the same way `/warm` already does). `_EMPTY_PANEL` was
  factored out of the existing `GET /{id}/recommendations` handler and reused here — a
  refactor of code THIS mission wrote earlier in the same session, not of any pre-existing
  endpoint.
- `services/frontend/communication_studio/SmartStartingPoints.tsx` (new).
- `services/frontend/app/studio/page.tsx` — `generate()` gained an optional prompt-override
  parameter (`generate(promptOverride?: string)`); its only existing caller (`onClick={generate}`
  on the manual Generate button) was updated to `onClick={() => generate()}` so it keeps
  reading from the textarea exactly as before — behavior for that button is unchanged.
  `enrichedPrompt()` was changed from a no-arg closure over `prompt` state to `enrichedPrompt(text:
  string)`, called with either the override or the textarea value — same output for the
  existing button, since it now passes `prompt` explicitly where it used to close over it.

**Live-verified** (not just argued): `POST /api/studio/session/recommendations` against the
real HR CSV domain (`/app/data/hr_data.csv`, one of the 14 `CANONICAL_DOMAINS` this whole
session's missions use as the standard validation set) returned `available: true` with 5
ranked KPIs, 2 forecast candidates, 3 drivers, and 4 AUTHORED business objectives ("Reduce
Attrition", "Retain Talent", "Improve Workforce Capability", "Increase Productivity" — sourced
from the HR knowledge pack via the scoped adapter). Frontend `tsc --noEmit` and the frontend
dev server's own compile log both show zero errors touching `SmartStartingPoints.tsx`,
`app/studio/page.tsx`, or `connectors.ts`. `GET /studio` returns `200`.

No API-level (`TestClient`) tests were added for the two new endpoints — this backend's test
suite has no existing `TestClient` tests for ANY endpoint in `api/studio_session.py`
(including the pre-existing `/warm`, `/from-dataset/{id}`, `/{id}/message`); every studio
test in this codebase exercises the underlying functions directly
(`studio_session.create_session`/`apply_message`/now `recommendations.
build_recommendation_panel`), which is what `test_studio_recommendations.py` already does.
The two endpoints are thin resolution/threading wrappers around that already-tested function,
verified live above rather than by a new, inconsistent test style.

## Conclusion

No analytics output changed by this mission. The one behavior that IS new — the adapter
scoping described above — is additive, provably non-leaking, and does not alter what any
existing GENERATE/PACKAGE turn or QA/audit run produces. Every KPI/forecast/driver/objective
the panel shows is a direct read of intelligence the platform already computed the same way
it always has; clicking any of them produces output indistinguishable from typing the
equivalent prompt by hand.
