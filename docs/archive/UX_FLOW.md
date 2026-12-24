# AI Studio — UX Flow (Smart KPI Recommendation Panel)

## Before this mission

1. User connects a source / uploads a dataset → `POST /api/studio/session` opens a session.
2. `StudioCanvas` shows a static "Your canvas is empty — describe what you want in the chat"
   placeholder.
3. `StudioComposer` shows a flat, unranked list of up to 10 column names (measures ∪ ratios ∪
   dimensions, first 10 by whatever order the model returned them).
4. User has to already know what to ask for.

## After this mission

1. User connects a source / uploads a dataset → the same `POST /api/studio/session` call
   opens a session — **unchanged**.
2. The page (`page.tsx`) fires `GET /api/studio/session/{id}/recommendations` in parallel
   with the normal session load. This is the one new network call in the flow.
3. While it resolves, `StudioCanvas` shows a small "Analyzing your data…" spinner state
   instead of the old static placeholder — only for the pre-first-turn case.
4. On response, `StudioCanvas` renders the Smart Recommendation Panel:
   - **Dataset Summary** — domain (if resolved), metric/dimension counts, time grain,
     forecast-supported flag.
   - **⭐ Recommended KPIs** — top 5, ranked, each with confidence % and a short "why".
   - **📈 Forecast Candidates** — chips.
   - **🔍 Suggested Drivers** — chips.
   - **🎯 Business Objectives** — chips.
5. Simultaneously, `StudioComposer`'s chip bar (always visible, not just pre-first-turn)
   regroups from the flat list into the same five categories, sourced from the identical
   payload (fetched once, shared — not fetched twice).
6. User clicks a KPI / forecast candidate / driver / objective:
   - A card/chip click in the **canvas panel** composes a full sentence and calls the
     existing `send()` → `POST /message` immediately (auto-generate, per Step 7).
   - A chip click in the **composer bar** inserts the token into the text box (same behavior
     the old flat chips had) — the user can combine several before submitting.
7. `apply_message` classifies the composed/typed text exactly as it always has (first turn
   always `GENERATE` — `studio_dialogue/classifier.py:106-107`); the dashboard that comes
   back is indistinguishable from one produced by a user who typed the same sentence
   unprompted (proven in `SMART_PANEL_REGRESSION_REPORT.md`).
8. If the user types before the panel resolves, or the panel comes back `available: false`
   (e.g. an unsupported/degenerate source), nothing blocks them — the composer still accepts
   free text and falls back to the flat vocabulary chips it always had.

## States

| State | Canvas | Composer chips |
|---|---|---|
| Session just opened, panel loading | Spinner ("Analyzing your data…") | Flat vocabulary (fallback) |
| Panel loaded, no turns yet | Full recommendation panel | Grouped sections |
| Panel unavailable/errored, no turns yet | Old static empty-state placeholder | Flat vocabulary (fallback) |
| First turn sent (artifact exists) | Live dashboard/deck/memo snapshot | Grouped sections (still visible) |
| Every artifact undone, turns > 0 | Old static empty-state placeholder | Grouped sections (still visible) |

No state removes the ability to type a free-text prompt — the panel is additive, never a
gate.

## Addendum — the compose screen (`/studio`, "New Analysis")

This is the OTHER front door — the one shown in the screenshot that prompted this addendum
(`postgresql · dvdrental` selected, semantic controls open on the right). It has no session
yet; the flow is:

1. User opens `/studio`, picks a Source from the dropdown (a saved database connection or
   dataset) — exactly as before.
2. The existing "pre-warm the cache" effect fires (`studioApi.warm`) — unchanged — and a new,
   parallel effect fires `studioApi.previewRecommendations` for the same source.
3. While it resolves, a small "Analyzing your data for KPI recommendations…" line replaces
   the generic template grid.
4. On response, the generic "Start with a business question" grid is replaced by
   `SmartStartingPoints`: Dataset Summary checklist, then ⭐ Recommended KPIs / 📈 Forecast
   Candidates / 🔍 Suggested Drivers / 🎯 Business Objectives, each card captioned in plain
   text (not icon-only).
5. Clicking a card opens a session on the selected source AND navigates straight to the
   generated dashboard/deck — no need to also press the manual "Generate" button. The
   textarea + manual Generate button remain fully functional alongside the cards (typing
   still works; the cards are additive, not a replacement for free text).
6. If the panel comes back `available: false` (or no source is picked yet), the original
   generic `BUSINESS_QUESTIONS` grid is shown — never a blank space.
