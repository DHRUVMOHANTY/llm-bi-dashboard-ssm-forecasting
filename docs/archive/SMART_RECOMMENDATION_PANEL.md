# AI Studio — Smart KPI Recommendation Panel

A UX mission, not an analytics mission. Nothing in Executive Metric Hierarchy, Canonical
Analysis, Decision Layer, Evidence Coverage, Ranking, Forecasting, Analytics Evaluation,
Executive QA, Dashboard/Memo/Presentation rendering, Business Plausibility, the
Recommendation/Driver/Risk Engine, the Widget/KPI Planner, or prompt generation was
modified. Every section of the panel is a read over intelligence those exact engines already
compute for a GENERATE/PACKAGE turn (`studio_session/orchestrator.py::_build_canonical_
analysis`) — this mission only exposes it earlier, before the user has typed anything.

## What was built

### Backend — `services/backend/studio_session/recommendations.py` (new)

One function, `build_recommendation_panel(config) -> dict`. For a connected source it:

1. Loads the model/catalog (`runtime_query_engine.default_engine.get_bundle` — the same
   cached call `create_session` already makes).
2. Runs `intelligence_layer.build_semantic_intelligence(config, prompt=None, controls=None,
   time_grain="month")` — the exact Phase 28 call `_session_intelligence` makes for a real
   turn, just with no prompt/focus narrowing. This is where ranking, forecasts, drivers,
   risks, recommendations, and evidence coverage all come from; nothing here re-derives any
   of them.
3. Classifies and scores every measure via `executive_metric_intelligence.classify_metric` /
   `score_business_importance` (Phase 67A, unmodified) — the SAME Executive Metric Hierarchy
   and Business Importance Score used everywhere else in the platform.
4. Reads forecast candidates straight from the `forecasts` dict `forecasts_for` already built
   (Phase 26 S1) — never recomputed.
5. Reads driver candidates straight from `bundle.drivers` (`driver_engine`, unmodified).
6. Reads Business Objectives from `executive_business_reasoning.objective_engine.
   executive_objectives` (Phase 69 Module 1, unmodified) — authored-if-the-pack-names-them,
   derived from `concept_role` otherwise, exactly as that module already behaves for every
   other consumer.

Every step is wrapped so a failure degrades the panel (fewer sections, or
`available: false`) rather than raising — the same non-fatal discipline every
`_build_canonical_analysis` step already follows.

**One deliberate, scoped use of `narrative_adapter_enabled()`** (Phase A's own precedented
context manager): `_adapter_for()` builds the Phase 54B Narrative Adapter for the duration of
this one function call only, so Executive Objectives and the authored-KPI importance signal
are actually populated (that data is off by default — `EKL_NARRATIVE_ADAPTER` is disabled
process-wide). The flag is restored the instant the `with` block exits; this cannot leak into
any other request, and it does not touch `qa_engine`/`knowledge_audit`'s own usage of the same
context manager. See `SMART_PANEL_REGRESSION_REPORT.md` for why this doesn't count as an
analytics change.

### Backend — `GET /api/studio/session/{id}/recommendations` (new, `api/studio_session.py`)

Loads the session (already open from `POST /api/studio/session` or `/from-dataset/{id}`),
calls `build_recommendation_panel(session.config)`, returns the panel. Read-only — it does
not touch `session.turns`, `session.artifacts`, or persist anything. Never fatal: an
exception returns the same `available: false` empty shape the builder itself returns on
failure, so a recommendation-panel bug can never break the studio's opening screen.

### Frontend

- `shared/utilities/connectors.ts` — `RecommendationPanelData` + friends (typed mirror of the
  backend payload), `studioApi.recommendations(id)`.
- `_components/RecommendationPanel.tsx` (new) — presentational; renders Dataset Summary,
  ⭐ Recommended KPIs (rank, confidence %, why-chips), 📈 Forecast Candidates,
  🔍 Suggested Drivers, 🎯 Business Objectives. Takes `data`/`loading` as props (fetched once
  by the page, not by the component) and an `onSend` callback.
- `_components/StudioCanvas.tsx` — shown instead of the old static "Your canvas is empty"
  placeholder, but ONLY before the first turn (`session.turns.length === 0`); after that
  (e.g. every artifact undone) the original placeholder is unchanged.
- `_components/StudioComposer.tsx` — Step 8: the flat vocabulary chip list is now grouped
  into ⭐/📈/🔍/🎯/📊 sections sourced from the same panel payload, falling back to the
  original flat list when the panel is still loading or unavailable — the composer never
  shows nothing.
- `app/studio/chat/[id]/page.tsx` — fetches the panel ONCE per session id and passes it to
  both `StudioCanvas` and `StudioComposer`, so opening a workspace never triggers this
  (moderately expensive) intelligence build twice.

## Confidence and "why" — not a new judgment

The confidence % is `executive_metric_intelligence.score_business_importance`'s existing
0-100 score, unrounded logic untouched. The "why" checklist is a direct, mechanical mapping
from that function's own itemized `components` dict (already computed, already used for
`qa_engine`'s explainability) to short labels:

| Component fires (`> 0`) | Displayed reason |
|---|---|
| `ekl_priority` | Executive importance |
| `forecast_relevance` | Forecast supported |
| `business_criticality` | High business impact |
| `risk_contribution` or `recommendation_strength` | Strong evidence |
| `driver_strength` (or >1 driver in EvidenceCoverage) | Multiple supporting drivers |
| `cross_domain_importance` | Core business KPI |

No new scoring rule was written; this table is presentation only.

## Addendum — the panel also appears on the AI Workspace compose screen (`/studio`)

The mission's "whenever I use a dataset or database in AI Studio" requirement covers TWO
front doors, not one:

1. `app/studio/chat/[id]/page.tsx` — the conversational canvas, where a session already
   exists (covered above).
2. `app/studio/page.tsx` — the "New Analysis" compose screen (Phase 23's AI Workspace),
   where a user picks a Source (saved database or dataset) BEFORE any session is opened.
   This is actually the primary front door — `/studio` — and it had no recommendation
   surface at all; it showed a generic, hardcoded "Start with a business question" template
   grid (`communication_studio/constants.ts::BUSINESS_QUESTIONS`) regardless of what data was
   selected.

**Backend** — `POST /api/studio/session/recommendations` (new, `api/studio_session.py`,
distinct from the `GET /{id}/recommendations` above): resolves a source the SAME way `POST
/api/studio/session/warm` already does (`dataset_id` or inline `config`, no session required),
then calls the identical `build_recommendation_panel`. Runs the panel build via
`run_in_threadpool` — required because `build_recommendation_panel` internally calls
`asyncio.run()`, which cannot nest inside this endpoint's own running event loop (the same
`asyncio.run()`-nesting hazard Phase A's CI gate hit and documented); `open_from_dataset` in
the same file already uses this exact `run_in_threadpool` pattern for the same reason.

**Frontend** — `communication_studio/SmartStartingPoints.tsx` (new): renders the Dataset
Summary + four card groups in the SAME grid-card visual language the existing
`BUSINESS_QUESTIONS` grid already used, so it's a drop-in replacement, not a new UI language.
`app/studio/page.tsx` fetches the panel in a `useEffect` mirroring the existing `warm`
pre-fetch (same trigger: `selectedKey` change), and shows `SmartStartingPoints` in place of
the generic grid whenever a source is selected and the panel resolves with data — falling
back to the original `BUSINESS_QUESTIONS` grid when no source is selected yet, or the panel
comes back `available: false`.

Clicking any card calls a refactored `generate(promptOverride?: string)` directly — no
detour through the prompt textarea's own React state — so a click opens the session and
navigates straight to the generated surface, matching Step 7's "no manual typing required."

**Every card names its own category in plain text**, not just an icon — `CLICK_ACTIONS.md`'s
addendum has the exact card anatomy.

## What the panel does NOT do

- It never generates a dashboard/presentation/memo itself — every click composes a plain
  natural-language sentence and calls the SAME `onSend`/`POST /message` pipeline a typed
  prompt already uses (`CLICK_ACTIONS.md`).
- It never writes to `session.schemas`/`session.artifacts` — confirmed by
  `test_recommendation_panel_never_generates_an_artifact`.
- It never mutates ranking, forecasts, drivers, or objectives — it only reads what those
  engines already returned for this request.
