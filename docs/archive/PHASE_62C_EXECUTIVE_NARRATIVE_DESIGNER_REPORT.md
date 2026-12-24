# Phase 62C — Executive Narrative Designer

**Scope discipline:** composition only. No new analytics, no LLM, no change to governance,
StoryPlan ordering, metrics, decisions, confidence computation, or EKL. Every field surfaced in
this phase was already computed by an existing engine (`insight_graph.enrich_slides`, Phase 31.2;
`entity_intelligence.EntityRootCause`, Phase 35/62B) — this phase only decides which of those
already-governed fields become a visible panel, and fixes one small backend gap where two of them
were computed once but never exposed with the discipline the others already had.

## Audit first (BE SMART, DON'T DUPLICATE)

Before writing anything, I read the full narrative stack: `insight_graph/slide_intel.py`
(`enrich_slides`, the single narrative engine that stamps `headline`/`evidence`/`implication`/
`action` on every content slide), the Phase 62B `slide_composer/` resolver, all 19 slide
components, and the `SlideNarrativeSchema` contract. Finding:

- **The four-part contract already existed and was already correct** — `_headline()` in
  `slide_intel.py` already writes real strategic sentences ("Growth is being purchased through
  margin sacrifice", "{metric} momentum is fading") instead of a bare chart title, exactly what
  the spec's item 1 asks for. **But `narrative.headline` was never rendered anywhere.** Every
  slide component printed `schema.title` (the plain "Revenue Trend"-style label) in its `<h2>`,
  and the takeaway band only ever read `.implication`/`.action`. The strategic headline the
  backend had been computing since Phase 31.2 was invisible on every slide.
- **Confidence existed on every matched object** (`BusinessSignal.confidence`,
  `RelationshipObservation.confidence`, risk/recommendation/forecast dicts' `"confidence"` key)
  but was never read into the narrative contract or shown anywhere on a slide.
- **Evidence was single-sentence only** (`narrative.evidence`) even though 2-4 supporting
  sentences were sitting on the SAME matched objects already used for `implication`/`action`.
- Root Cause (62B) was already excellent (case-aware layout, honest "Why attribution is
  unavailable" fallback) but its own per-case confidence (`rc.stasis.confidence`,
  `rc.chain.confidence`) was computed and typed on the schema, never displayed.

So the real gap was not "the engine doesn't compute this" — it was "the engine computes it, and
nothing renders it." That reframed the whole phase as a composition fix, consistent with the
constraint list.

## What changed

### Backend — one file touched: `insight_graph/slide_intel.py`

`_narrative_for()` now returns two **additive** keys, computed from the exact same slide-own
matched objects (`risk`/`rel`/`sig`/`rec`/`fo`) already used for `headline`/`implication`/`action`
— no new matching, no new estimate:

- `confidence: float | None` — the first non-null `.confidence` off the same matched objects, in
  the same priority order the headline/implication logic already uses. `None` (never `0`) when
  nothing matched — a fabricated confidence would be worse than an absent one.
- `evidenceList: list[str]` — up to 4 of the slide's own supporting sentences (the same
  `evidence`, `rel.observation`, `sig.behavior`, `risk.impact`, `rec.rationale`, `fo.statement`
  fields), **deduplicated against `implication`** so a sentence used as the "so what" is never
  also printed as a bullet — `risk.impact` and `fo.statement` are literally the same source
  `_implication()` already reads, so this exclusion was necessary, not decorative (caught and
  fixed via a dedicated unit test before it ever reached a screenshot).

Existing keys (`headline`, `evidence`, `implication`, `action`) are byte-for-byte unchanged; every
existing consumer (memo, dashboard's `presentation_quality_audit`, the 31.2/31.3 test suites)
is unaffected — confirmed by running them unmodified against the new code (all green).

### Frontend

- **`shared/schema_types/presentation.ts`** — `SlideNarrativeSchema` gains `confidence?`/
  `evidenceList?` (optional, additive). `narrative?: SlideNarrativeSchema` added to
  `StatSlideSchema`, `KpiSlideSchema`, `InsightSlideSchema` (Chart/Forecast already had it from
  62B) — these are already stamped by `enrich_slides` at runtime; only the TypeScript contract was
  missing.
- **`presentation_engine_v2/slide_composer/index.ts`** (extended, not duplicated) —
  `resolveHeadline()` (headline-or-title, byte-identical fallback), `resolveConfidencePct()`,
  and `resolveInsightComposition()` alongside the existing `resolveChartComposition`/
  `resolveForecastComposition`, which now also carry `evidenceList`/`confidencePct`.
- **`ConfidenceBadge.tsx`** (new) — the one shared pill, rendered only when a confidence value is
  actually present.
- **`ComposedCard.tsx`** — added an optional `block` mode (renders children in a `<div>` instead
  of a `<p>`) plus a shared `EvidenceList` bullet component, since a list of sentences can't
  legally nest inside the existing `<p>`-wrapped card.

### Per-slide wiring

| Slide | Headline swap | Confidence badge | Evidence panel |
|---|---|---|---|
| **ChartSlide** | ✅ (both full & split layout) | ✅ header | ✅ new "Evidence" card next to Business Implication/Recommendation |
| **ForecastSlide** | ✅ | ✅ existing badge row | ✅ new "Evidence" card |
| **StatSlide** | ✅ (kicker line) | ✅ | — (single number, no room; kept minimal) |
| **KPISlide** | *not swapped, deliberately* | ✅ (when present) | — |
| **InsightSlide** | *not swapped, deliberately* | — | ✅ new shared "Business Meaning"/"Action" footer below the observation cards |
| **RootCauseSlide** | already good (62B) | ✅ (case's own `stasis.confidence`/`chain.confidence`) | already good (62B) |

**Why KPI/Insight titles were deliberately NOT swapped to the headline:** these are *cluster*
slides ("Executive KPI Summary", "Key Business Insights", "Strategic Recommendations") — section
labels, not single-metric findings. `_headline()`'s own fallback branch
(`f"What {title} tells us"`) is explicitly designed, per its own comment, for a single chart/stat
title ("never leave a bare 'Sales by Region' chart title") — the metric-matching that produces a
real headline (`_metric_from_title`) almost never fires against a generic section title. Wiring
the swap in anyway would have visibly regressed these slides to "What Executive KPI Summary tells
us" — confirmed by inspecting the live-generated schema before writing any frontend code. Chart/
Forecast/Stat are true single-metric slides, so the same fallback is exactly the "Sales by Region"
→ "What Sales by Region tells us" case it was built for, and the swap is a clear win there
(screenshot below). This was a judgment call made by reading the engine's own design intent,
not by guessing.

## Validation

**Unit tests** (both new, both green, run against the live containers):
- `tests/test_executive_narrative_designer_62c.py` (backend, 6 tests) — confidence pass-through
  with no recomputation, evidence-list dedup against implication, 2-4 item cap, byte-identical
  existing keys, hero/section exemption preserved.
- `slide_composer/__tests__/index.test.ts` (frontend, +9 new cases, 15 total) —
  `resolveHeadline` fallback behavior, `resolveConfidencePct` null-safety, evidence-list
  pass-through, `resolveInsightComposition` collapse-when-absent.

**Regression:**
- Backend: full suite, twice — same 4 pre-existing order-dependent failures as the Phase 62B
  baseline (`RuntimeError: no current event loop in thread MainThread` inside `forecasts_for`,
  all pass in isolation, none touch presentation/insight_graph code). 0 new failures.
- Frontend: `tsc --noEmit` — 17 pre-existing errors (same count as 62B baseline), none in any
  file this phase touched.

**Live end-to-end** (Studio PACKAGE API → real generated deck, headless-browser screenshots,
not mocks — `crm_data` dataset):

- **Chart slide, headline swap working exactly as designed**: title "Customer Lifetime Value
  Analysis" → rendered headline **"Customer Lifetime Value is growing steadily"**, with a
  **"50% confidence"** badge, a **Business Implication** card, and a new **Evidence** card
  showing 2 real bullets with no duplicate text.
- **KPI slide**: title correctly left as "Executive KPI Summary" (no headline swap, per the
  design decision above); no confidence badge (correctly absent — this slide's title never
  matched a governed metric, and no confidence was fabricated to fill the space).
- **Root Cause slide (`below_noise` case)**: "No Reliable Root Cause" with the honest "Why
  Attribution Is Unavailable" panel from 62B; no confidence badge, correctly absent since this
  case has neither `stasis` nor `chain` data to source one from.
- **A second chart slide surfaced a pre-existing (not-Phase-62C) quirk worth documenting**:
  `_relationship_for()` (Phase 31, unmodified) falls back to the *first* relationship in the
  graph when no relationship names the slide's own metric — so a "Record Count" chart picked up
  an unrelated relationship's headline ("Customer Value And Experience Has Plateaued") and an
  empty `implication`. Because `confidence`/`evidenceList` are computed from that *same* matched
  object, they stayed internally consistent with it (a real confidence, one real evidence
  sentence) rather than contradicting it — and the frontend's `evidenceOf()` filter correctly
  dropped two blanked-out evidence-list entries (a downstream banned-phrase scrub leaves emptied
  strings in place rather than removing them — pre-existing `entity_intelligence.scrub_schema`
  behavior, also unmodified) instead of rendering empty bullets. No crash, no empty card, no
  fabricated Business Implication was shown. This is flagged here for visibility, not fixed:
  `_relationship_for`'s global fallback and the scrub's in-place blanking both live in
  protected/pre-existing systems (Phase 31 relationship matching, Phase 35/62B banned-phrase
  scrub) outside this phase's "composition only, no reasoning changes" mandate.

## Story flow / StoryPlan

No slide type added, removed, or reordered. `SectionSlideSchema`'s existing `drivers`/
`forecastOutlook`/`recommendations` support panel (62B) already carries the Situation → Drivers →
Risks → Forecast → Recommendation arc between acts; this phase only makes each individual slide's
own headline/confidence/evidence legible, it does not touch the arc.

## Not done (out of scope, flagged not fixed)

- **Per-KPI-item confidence** (spec item 7's literal "top KPI with... confidence") would require
  the KPI-builder (dashboard/presentation) to attach a `confidence` field to each `KpiItem` —
  a backend computation change to a protected builder, not a composition change. What ships
  instead is the slide-level `narrative.confidence`, shown only on the rare KPI slide whose
  title happens to match a tracked metric.
- **RecommendationSlide** was audited and left untouched: its items (`title`/`description`/
  `priority`/`impact`/`effort`) already satisfy "reuse existing recommendation, never invent" —
  the underlying dict built by `_build_recommendation_slide` doesn't carry a `confidence` field
  in the metadata-derived path, so there was nothing new to surface without inventing one.

## Files changed

- `services/backend/insight_graph/slide_intel.py` — additive `confidence`/`evidenceList`.
- `services/backend/tests/test_executive_narrative_designer_62c.py` — new, 6 tests.
- `services/frontend/shared/schema_types/presentation.ts` — schema typing only.
- `services/frontend/presentation_engine_v2/slide_composer/index.ts` — new resolvers.
- `services/frontend/presentation_engine_v2/slide_composer/ConfidenceBadge.tsx` — new.
- `services/frontend/presentation_engine_v2/slide_composer/ComposedCard.tsx` — `block` mode +
  `EvidenceList`.
- `services/frontend/presentation_engine_v2/slide_composer/__tests__/index.test.ts` — +9 tests.
- `services/frontend/presentation_engine_v2/slides/ChartSlide.tsx`,
  `ForecastSlide.tsx`, `StatSlide.tsx`, `KPISlide.tsx`, `InsightSlide.tsx`,
  `RootCauseSlide.tsx` — wiring only, no new reasoning.
