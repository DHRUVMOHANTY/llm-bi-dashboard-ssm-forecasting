# RFC-002 — Evidence Ownership Audit

Read-only. Validates the hypothesis `RFC001_BENCHMARK.md` closed with: that remaining
decisionLayer incoherence originates from evidence GENERATION (driver/risk/recommendation engines
anchoring to the wrong metric at Phase 28) rather than evidence RENDERING (a display-layer bug
`decision_layer_block` could fix by itself). No production file was modified — this audit's only
artifacts are the 5 reports it produces, plus two scratch capture scripts run from `/tmp` inside the
container and cleaned up afterward (never written under `/app`, so nothing leaked into the host
repo — the same discipline every prior mission in this project has followed).

## Method

Live full-package regeneration for all 14 canonical domains via `create_session` +
`apply_message("build the full package on the key business story")` — the exact production entry
point, unchanged, used by every prior mission. For each domain, read `ca.metric`,
`bundle.figures.lead_forecast_metric`, `{d.metric for d in bundle.drivers}`,
`{r.metric for r in bundle.risks}`, `{rc.metric for rc in bundle.recommendations_v2}`, and the
forecast candidate pool, straight off the `CanonicalExecutiveAnalysis`/`AnalyticsBundle` objects —
no dashboard/memo/presentation schema needed to be built to answer the ownership question, since
`decision_layer_block` (confirmed in RFC-001) renders these cards verbatim from the bundle with no
transform. A second, targeted live check probed `ca.evidence_coverage.by_metric[ca.metric]` on the
4 domains found mismatched, which is what surfaced this audit's central finding (see below).

## Step 1–2: Ownership trace and provenance matrix

Full per-domain, per-artifact detail: `PROVENANCE_MATRIX.md`. Headline finding: **every mismatch in
every domain traces to exactly one shared value — `registry.lead_forecast_metric`** (computed once
in Phase 28, before `ca.metric` or `evidence_coverage` exist). Drivers, risks, and recommendations
never diverge from each other or from that value; there is no case among the 14 domains where a
driver, risk, and recommendation card disagree with one another while the headline is a fourth,
different thing. This means the platform has ONE evidence-generation origin metric per domain, not
per-artifact independent choices — a materially simpler problem than "14 domains × 4 artifact types
= up to 56 independently-diverging picks."

## Step 3: Ownership percentages

| Artifact | Evaluable | Match | Ownership % |
|---|---|---|---|
| Forecast (lead_forecast_metric) | 14 | 10 | 71.4% |
| Driver cards | 9 | 6 | 66.7% |
| Risk cards | 9 | 6 | 66.7% |
| Recommendation cards | 12 | 8 | 66.7% |
| **Overall evidence ownership** | **44** | **30** | **68.2%** |

(Forecast Outlook — the one field RFC-001 already fixed — sits at 100% (8/8) and is not counted
again here; it is reported separately in `PROVENANCE_MATRIX.md` for completeness.) All 14 mismatch
cells collapse onto exactly 4 domains — LPG, CRM, Finance, Manufacturing — the same 4 the original
Rendering Coherence Audit found, now confirmed at the evidence-generation layer specifically.

## Step 4: Mismatch classification

Of the 6 categories the mission brief offered (Display mismatch / Generation mismatch / Pipeline
ordering / Legacy fallback / Missing evidence / Independent selection), the evidence supports
exactly two, in combination, for all 14 mismatch cells — never the other four:

- **NOT Display mismatch** — RFC-001 already proved this by elimination: overriding only the
  display/consumption point (`decision_layer`'s `lead` parameter) left driver/risk/recommendation
  cards completely unchanged, because they are literal field values assigned at generation time, not
  values re-derived at render time.
- **NOT Independent selection** — see Step 1–2 above; nothing independently diverges.
- **NOT Legacy fallback** — `_lead_metric()`'s `registry.lead_forecast_metric`-first priority is the
  current, live, only path every domain takes, not a deprecated branch being hit by accident.
- **Pipeline ordering, compounded by Missing evidence.** `registry.lead_forecast_metric` is computed
  in `intelligence_layer.figures._lead_forecast_metric`, using the SAME `hierarchy_preferred_headline`
  classifier `ca.metric` itself uses — but earlier (before `evidence_coverage` exists, so without its
  eligibility widening) and restricted to whatever `forecasts` dict `select_forecast_measures`
  already built. For LPG/CRM/Manufacturing, that candidate pool collapsed to a single item,
  `Record Count` — traced to `select_forecast_measures`'s own `build_context()` call (a third,
  independent, adapter-less metric-selection mechanism) picking `Record Count` as `ctx.headline` for
  these 3 domains, leaving no alternative for `_lead_forecast_metric` to have chosen even in
  principle. For Finance, the true headline (`Revenue Growth`) is a derived/computed metric, never a
  candidate a raw-measure forecast pool would include at all. Both are flavors of the same underlying
  defect: the evidence needed to make the right choice did not exist yet, at the point the choice had
  to be made.

## Step 5: Consumer analysis

Full producer→consumer chains, including which downstream consumers are metric-alignment-sensitive
versus metric-agnostic (a distinction not asked for explicitly but necessary to answer Step 6
honestly): `PIPELINE_CONSUMERS.md`. Headline finding: `qa_engine`'s two metric-alignment-sensitive
checks (`check_forecast_quality`, `check_consistency`) are not merely "unreachable" from this defect
— they are reachable, but structured so that a metric mismatch makes them silently *inapplicable*
rather than *failing*, which is the precise, verified reason RFC-001's regression pass measured QA
scores as byte-identical. A second, currently-live consumer — `analytics_evaluation`'s F012
over-focus evaluator — already fires on the mismatched domains today, for a related but distinct
reason (wrong-metric concentration, not genuine over-focus).

## Step 6: Item 3 impact analysis — the audit's central finding

Full detail: `ITEM3_IMPACT_ANALYSIS.md`. In brief: re-anchoring evidence generation by reordering the
pipeline (the obvious reading of Item 3) hits a real circular dependency (`ca.metric` needs
`evidence_coverage`, which needs `bundle`, whose drivers/risks/recs are what Item 3 wants to fix) and
remains genuinely High risk, confirming the original rating. But a live check found that
`evidence_coverage.by_metric[ca.metric]` — an existing, additive side-channel that already computes
evidence for up to 25 ranked candidates per request, using the identical engine functions — already
holds correctly-anchored driver/risk/recommendation evidence (plus a real forecast) for **all 4**
currently-mismatched domains. A swap-in that reads this already-computed evidence after `ca.metric`
is known, rather than reordering anything, is provably safe on the 10 already-matching domains
(argument-identical call signatures) and is projected to bring holistic decisionLayer coherence to
100% (13/13) on the 4 that aren't.

## Step 7: GO / NO-GO

Full reasoning: `GO_NO_GO_ITEM3.md`. **NO-GO on Item 3 as originally scoped** (pipeline reordering);
**GO on the evidence_coverage swap-in this audit discovered**, recommended as a narrowly-scoped
follow-on RFC, not implemented here. Coherence can plausibly exceed 95% without pipeline
reordering — the original premise of Step 7's question — but only via this specific mechanism, not
via architectural changes the original Item 3 framing implied were necessary.

## What did NOT change

No file under `services/backend` other than the two scratch capture scripts (run from `/tmp` inside
the container, never `/app`, cleaned up after use) was touched. No ranking, evidence generation,
rendering, QA, or Widget Planner logic was modified. Every number in this report and its four
companions was read from a live, unmodified system or projected transparently from that live data —
never assumed from the original Rendering Coherence Audit's findings without re-verification.

## Reports

`PROVENANCE_MATRIX.md`, `PIPELINE_CONSUMERS.md`, `ITEM3_IMPACT_ANALYSIS.md`, `GO_NO_GO_ITEM3.md`.
