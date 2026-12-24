# Phase 65A — Domain Intelligence (Reasoning Parity Across Knowledge Packs)

**Scope discipline:** this is a reasoning phase, not a wording/UI/styling phase. No new reasoning
engine was created. Every fix reuses existing, already-shipped machinery — the Phase 55
narrative-enrichment pipeline that Decision Intelligence has used since Phase 54D/55C — extended
to two more consumers (Risk Engine, Recommendation Engine). Nothing in StoryPlan, governance,
semantic parsing, forecasting, or presentation rendering was touched.

## The premise, audited first

The brief's premise was: *"Retail currently produces the strongest executive insights because its
knowledge pack is richer. Every domain must produce executive-quality reasoning equivalent to
Retail."* Before writing any code, that premise was tested directly against the codebase and found
to be **false as stated** — which changed the fix from "author more content for other packs" to
"wire the engines that were never consulting authored content at all."

### What was actually measured

**1. Knowledge pack content — retail is not the richest.** Counting KPIs / business rules /
relationships / business_events / templates directly from the pack JSON
(`knowledge/organizations/generic/*/`): `hpcl_retail` has 12 KPIs, 5 rules, 10 relationships, 4
motifs, and **zero `business_events`, no `templates` key at all**. `marketing` and `hr` (authored
one phase later) have 20 KPIs, 15 rules, 37–40 relationships, **10 business_events, 8–10
templates, plus a `kpi_dependency_graph`** — fields `hpcl_retail` doesn't even declare. By every
raw content metric checked, retail sits mid-to-low, not top.

**2. The real gap: two of five reasoning engines never had an adapter parameter at all.** Tracing
the five engines the brief asks to reuse (Driver Engine, Risk Engine, Recommendation Engine,
Decision Intelligence, Executive Narrator/forecast commentary):

| Engine | Consults the Narrative Adapter (EKL)? |
|---|---|
| `driver_engine/` | No — pure statistics, domain-agnostic (this is fine; see below) |
| `risk_engine/` | **No — no `adapter` parameter existed in the function signature** |
| `recommendation_engine/` | **No — no `adapter` parameter existed in the function signature** |
| `decision_intelligence/` | **Yes** — `_business_context_from_adapter()` + Phase 55C `enrich_decision_package()` |
| forecast commentary (`recommendation_engine._forecast_clause`, `executive_narrator/`) | No — deliberately domain-agnostic by design (Phase 61A) |

Only Decision Intelligence was ever wired to the adapter. This is **domain-uniform** — it affects
retail exactly as much as pipeline, LPG, marketing, HR, or any other pack. A dataset's risks and
recommendations were always generic-template English (`"{value} contributed {pct}% of {metric}
growth"`), regardless of how rich or thin its knowledge pack was, because the two engines that
produce risks and recommendations had nowhere to plug the pack in. Decision Intelligence's single
extra authored sentence (when it fires) is the only reason any surface ever looked more
"business-specific" than another, and that's a metric-name-match accident, not domain favoritism.

**3. A hypothesis investigated and ruled out.** Mid-audit it looked like `_build_session_adapter()`
in `studio_session/orchestrator.py` hardcoding `org="generic"` might mean the 11 "HPCL" packs
(`hpcl_retail`, `hpcl_pipeline`, `hpcl_lpg`, …) could never be found at all, since the resolver is
literally org-scoped (`enterprise_knowledge/loader.py:packs_for_org`). Checked directly:
`knowledge/organizations/generic/hpcl_pipeline/`, `.../hpcl_lpg/`, `.../hpcl_retail/` — every pack,
HPCL or not, is authored under org `generic` with the "hpcl_" prefix baked into the *business
unit* name, not a separate org. `org="generic"` is correct and matches the documented Phase 52
constraint ("packs MUST be generic-org BUs"). Live-validated below: all packs resolve with
confidence 1.0 against their matching dataset. **Ruled out** — noted here so a future investigator
doesn't re-walk the same dead end.

**4. Driver Engine — already honest, correctly, domain-uniformly.** Checked for the brief's
"critical bugs" (`Driver = 0/None/Unknown/Column Index/""`): `driver_engine/engine.py` never
fabricates a driver label — a driver's label is always the resolved semantic model's metric/
dimension-value name, and when evidence is below the materiality/consistency gate it returns `[]`,
never a placeholder. This discipline already existed before this phase and needed no change.

## The fix

Reused the exact contract Decision Intelligence already proved safe (Phase 54D/55C): a **read-
only, additive, gated** enrichment pass. `narrative_enrichment/enrich.py` already had
`build_enrichment(metric, adapter)` — a metric→authored-KPI resolver plus a fully-traced context
block, shared by all six existing 55A–F consumers. Two new entry points were added, mirroring
`enrich_decision_package()` line for line:

```
enrich_risk(risk, adapter, *, metric=None)            # narrative_enrichment/enrich.py
enrich_recommendation(rec, adapter, *, metric=None)    # narrative_enrichment/enrich.py
```

Each is a no-op unless the adapter is available AND the risk's/recommendation's own `metric`
resolves to an authored KPI (same two-pass name/concept_id match every other consumer uses). When
it fires, it appends **one** authored, definitional clause — `risk.impact` for risks,
`rec.rationale` for recommendations — and attaches a `business_context` dict (new optional field
on both Pydantic models, same pattern as `DecisionPackage.business_context`). Severity, confidence,
score, type, evidence, mitigation, action, urgency, and ordering are never touched. Idempotent
(calling twice does not double-append).

### Wiring (the actual "reuse the pipeline" work)

- `risk_engine/engine.py` — `build_risks()` / `risks_from_bundle()` gained an optional
  `adapter=None` parameter; each emitted risk is enriched before the sorted list is returned.
- `recommendation_engine/engine.py` — same shape for `build_recommendations()` /
  `recommendations_from_bundle()`.
- `intelligence_layer/__init__.py` — `assemble_intelligence()` and `build_semantic_intelligence()`
  now accept and forward `adapter=None` to both engines (they already forwarded `ranking`/
  `polarity` via `**kw`, so this is additive).
- `studio_session/orchestrator.py::_build_canonical_analysis` — the session's Narrative Adapter
  was already being built (`_session_adapter(session)`), but *after* the intelligence bundle
  (risks/recommendations) had already been assembled, so it never reached those two engines. Moved
  the (cheap, cached) adapter construction to the top of the function and threaded it through
  `_session_intelligence(session, adapter=adapter)` — one-line reorder, no new I/O, no behavior
  change for any consumer that doesn't look at `business_context`.
- `narrative_enrichment/__init__.py` — exported the two new functions.
- The older one-shot generation path (`query_presentation/builder.py`,
  `build_query_presentation_with_forecast`) was left untouched — it doesn't build or forward an
  adapter to `build_semantic_intelligence` today, and rewiring that separate, already-documented
  code path was out of scope for this phase (see Known Limitations).

Nothing about *which* recommendation/risk gets emitted, its score, its ranking, or its materiality
gate changed. This is wording enrichment only, exactly like 55A–F.

## Before / after (live, real datasets, real column names)

Validated against `hpcl_retail_data.csv`, `marketing_data.csv`, `hpcl_pipeline_data.csv`,
`hpcl_lpg_data.csv`, `hr_data.csv` with `EKL_NARRATIVE_ADAPTER` forced on. Domain resolution
confidence was **1.0 for all five** — every dataset's real columns matched its own pack cleanly.

| Dataset | Resolved pack | Risks enriched | Recs enriched |
|---|---|---|---|
| hpcl_retail_data.csv | hpcl_retail (Fuel-Station Retail) | 2/2 | 1/1 |
| marketing_data.csv | marketing (Marketing & Commercial Growth) | 2/2 | 1/1 |
| hpcl_pipeline_data.csv | hpcl_pipeline (Pipeline Operations & Transmission) | 2/2 | 1/1 |
| hpcl_lpg_data.csv | hpcl_lpg (LPG Bottling & Distribution) | 2/2 | 1/1 |
| hr_data.csv | hr (Human Resources & Workforce) | 2/2 | 1/1 |

**Pipeline recommendation rationale**

- Before: *"TopSegment contributed 70% of pipeline_throughput growth and the outlook is positive —
  pipeline_throughput is projected to grow 12% over the next 12 months."*
- After: same sentence **+** *"In business terms, How much product the pipeline actually moved."*

**Pipeline risk impact**

- Before: *"The projected 12% pipeline_throughput growth rests on continued strength in
  TopSegment. A slowdown there would materially reduce projected pipeline_throughput over the next
  12 months."*
- After: same **+** *"In business terms, How much product the pipeline actually moved."*

**HR recommendation rationale**

- Before: *"TopSegment contributed 70% of employee_retention_rate growth and the outlook is
  positive — employee_retention_rate is projected to grow 12% over the next 12 months."*
- After: same **+** *"In business terms, Employees kept."*

This is the same mechanism, the same clause structure, and the same "authored definitional
sentence, never a data claim" discipline the platform already applies to Decision Intelligence —
now firing uniformly across every domain instead of only one engine.

## Architecture changes

None to the reasoning architecture. Additive fields only:

- `risk_engine/models.py` — `Risk.business_context: dict | None = None`
- `recommendation_engine/models.py` — `Recommendation.business_context: dict | None = None`
- `narrative_enrichment/enrich.py` — two new functions, zero changes to the six existing ones
- Optional `adapter` keyword threaded through four existing call chains (all default `None`,
  all backward compatible)

## Files modified

```
services/backend/narrative_enrichment/enrich.py        + enrich_risk, enrich_recommendation
services/backend/narrative_enrichment/__init__.py       export the two new functions
services/backend/risk_engine/models.py                  + business_context field
services/backend/risk_engine/engine.py                  + adapter param, enrichment call
services/backend/recommendation_engine/models.py        + business_context field
services/backend/recommendation_engine/engine.py        + adapter param, enrichment call
services/backend/intelligence_layer/__init__.py          thread adapter through assembly
services/backend/studio_session/orchestrator.py          build adapter before the bundle, forward it
services/backend/tests/test_narrative_enrichment_65a.py  new, 24 tests
```

## Regression

Full backend suite re-run after all changes: same 4 pre-existing order-dependent
`RuntimeError: no current event loop in thread 'MainThread'` failures seen in every prior session's
baseline (Northwind forecast-path tests that share an event loop across test order — unrelated to
this phase), **zero new failures**. Directly-affected suites re-run in isolation and green:
`test_risk_engine.py`, `test_recommendation_engine_v2.py`, `test_intelligence_layer.py`,
`test_narrative_enrichment_55c.py` (proves Decision Intelligence's existing enrichment is
untouched), `test_studio_session.py`. New `test_narrative_enrichment_65a.py` — 24/24 passing,
covering: no-op without/with disabled adapter, enrichment firing on name match and concept-id
match, appended-clause content and idempotence, zero-unsupported-statement verification (every
appended clause is verbatim-traceable to authored text), determinism, unauthored-metric no-op,
and engine-level `adapter=None` byte-identical guarantee for both `build_risks` and
`build_recommendations`.

## Performance impact

Negligible. The enrichment pass is a handful of dict/string operations per risk/recommendation
(typically 1–3 objects per request) gated on `adapter.is_available` — when the adapter is disabled
(the default, `EKL_NARRATIVE_ADAPTER` unset) the very first check short-circuits with zero
allocation. No new I/O, no new database or model calls, no change to forecast computation.

## Known limitations / recommended follow-up (not done in this phase)

1. **Metric-name matching stays exact/concept_id only.** `_primary()`'s two-pass lookup (case-
   insensitive name match, then normalized concept_id match) is unchanged. Packs already author
   `synonyms.json` and per-concept `aliases`, but that alias data isn't threaded through the
   Phase 54B `BusinessKPIContext` DTO today. Broadening the match to consult aliases would touch
   four files across the EKL core (`context/models.py`, `context/builder.py`,
   `context/narrative_adapter.py`, `narrative_enrichment/enrich.py`) and risk the six already-
   wired 55A–F consumers; deliberately left alone this phase given the "reuse, don't touch the
   EKL core" risk/reward tradeoff. On the five real datasets tested here it didn't matter — every
   metric name matched its concept_id directly — but a dataset with more creative column naming
   could still miss enrichment even when its domain resolves correctly.
2. **The one-shot generation path (`/api/generate/presentation`, `/api/generate/dashboard` via
   `query_presentation/builder.py`) still doesn't build or forward an adapter into
   `build_semantic_intelligence`.** Only the Studio PACKAGE path was rewired. That path was already
   documented as the older, simpler pipeline sharing nothing below `run_semantic_parse`; extending
   it was out of scope here but would be a natural next step if one-shot-generated artifacts need
   the same parity.
3. **Content backfill not attempted.** `hpcl_retail`'s `narratives.json` still has no
   `business_events`/`templates`/`kpi_dependency_graph` keys, unlike the later-authored generic
   packs. This doesn't block the Phase 65A fix (enrichment only reads `executive_reasoning`/
   `business_rules`/`relationships`, all of which retail has), but a future authoring pass could
   still enrich retail's narrative depth to match marketing/hr's.
4. **Driver Engine and forecast-commentary remain intentionally domain-agnostic.** This was
   verified as correct-by-design, not a gap: Driver Engine's statistical discipline (never
   fabricating a label, `[]` when evidence is insufficient) and Executive Narrator's Phase 61A
   "no fabricated causal clauses" guarantee both hold regardless of domain, and reusing the
   knowledge pack there would require inventing new causal claims — exactly what the brief
   prohibits ("never invent causes").

## Stop condition

Validation complete: audit performed and documented before any code change; fix reuses only
existing engines (Risk Engine, Recommendation Engine, Decision Intelligence's proven pattern,
the Phase 55 narrative-enrichment module); live-validated across five real domain datasets with
uniform 100% enrichment firing; full regression clean against the established baseline. No further
action taken per the mission's "stop after validation."
