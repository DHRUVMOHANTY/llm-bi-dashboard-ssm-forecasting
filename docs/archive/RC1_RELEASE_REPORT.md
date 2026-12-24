# RC1 Release Report — Production Stabilization (v1.0.0)

## Mission and scope discipline

Explicit brief: freeze architecture, no new features, no new intelligence engines, no new UI
redesign, no LLM integration — a production stabilization release. Fix only confirmed defects; no
speculative improvements; no refactoring unless directly required by a confirmed production defect.
A separate, tacked-on requirement asked that the AI Studio "Start with a business question"
quick-start cards — observed live to only feel right on Retail — be extended to work across all
domains, reflecting on all three artifacts (dashboard/presentation/memo). Because that requirement
traces directly to Defect Register entries D-01 and D-02 from `PHASE_66A_EXECUTIVE_QA_REPORT.md`
(previously found, root-caused, and *deliberately left unfixed* pending a dedicated phase), the user
was asked up front how to treat it against the "no new features" constraint, and chose: **include
as bounded defect fixes in RC1**, using exactly Phase 66A's own already-published suggested fixes,
re-validated with a full regression before shipping. Nothing else was touched.

## What was read first

`PROJECT_STATUS.md` (confirmed stale — last reviewed 2026-07-01, predates Phase 51's 19 authored
EKL packs and everything through Phase 66A), `PHASE_64A_ENGINEERING_HANDOVER_REPORT.md`,
`PHASE_65A_DOMAIN_INTELLIGENCE_REPORT.md`, `PHASE_65B_BUSINESS_REASONING_ENGINE_REPORT.md`,
`PHASE_66A_EXECUTIVE_QA_REPORT.md`, `QUALITY_DEFECT_REGISTER.md`, and
`EXECUTIVE_QUALITY_SCORECARD.md`.

## Understanding the "business question" report first

`services/frontend/communication_studio/constants.ts::BUSINESS_QUESTIONS` defines 7 canned English
prompts ("Executive dashboard on revenue growth trends...", "Dashboard on top products by revenue,
product category breakdown and inventory levels...") that get inserted into the same composer any
free-text prompt uses — nothing in the frontend hardcodes "retail." The reason they read as
retail-only is that the underlying reasoning pipeline they route through was the thing that
degraded on non-retail domains — exactly D-01 (wrong domain resolution) and D-02 (headline metric
never an authored KPI, silently blocking all downstream enrichment). Fixing those two, at their
already-documented root cause, is therefore the correct and sufficient fix for the reported symptom
— no frontend change was needed or made.

## D-01 — domain resolution false positives (fixed, bounded)

**Root cause (from Phase 66A, re-confirmed by direct instrumentation before touching anything):**
`enterprise_knowledge/index.py::ConceptIndex.match_token` scored fuzzy token overlap directionally —
`|intersection| / |column tokens|`. A column reducing to one common word after stopword-stripping
(e.g. Chinook's `"Company"`, `"Name"`, `"BillingState"`) could hit a spurious 1.00 "match" against
any concept whose alias list happened to contain that word, with zero penalty for how large or
generic that concept's own vocabulary was.

**Live instrumentation before the fix** (real Chinook/Superstore schemas, via a throwaway script run
against the actual `resolve_domain`/`ConceptIndex` code):

```
Chinook  -> generic/saas             score=16.90  (16/33 columns "explained")
             'Company' -> customer_segment  inter={company}  overlap=1.00
             'BillingState' -> subscription_status  inter={billing,state}  overlap=1.00
Superstore -> generic/retail vs generic/hpcl_supply_chain — razor-thin margin (8.70 vs 8.40)
```

**Fix applied, attempt 1 (reverted)**: replaced `ConceptIndex.match_token`'s directional formula
directly with the symmetric Ochiai/cosine coefficient. This fixed Chinook/Superstore as intended
(confirmed via the same live instrumentation, before/after: Chinook's confidence 1.00 → 0.50;
Superstore's winner flipped `hpcl_supply_chain` → `retail`) — but the subsequent **full pytest
regression run caught a real, new failure**: `test_open_vocabulary_concepts_resolve`
(`tests/test_enterprise_knowledge_48.py`), previously passing, now failed. Root cause:
`ConceptIndex.match_token` also backs `mapper.py::_candidates` — the column-to-KPI-concept mapping
path — whose confidence composition (`confidence.py::method_base`, `compose()`) is calibrated
against the *original* directional scale, and which also multiplies every column's mapping
confidence by the resolved domain's own confidence ("don't trust a concept more than its domain,"
per `confidence.py`'s own docstring). Changing the domain-scoring formula silently lowered
domain confidence for weak-evidence schemas, which cascaded into lowering a real, legitimate
column mapping (Northwind logistics' `Shipping_Loss` → `shipment_loss_rate`, confidence 0.7546→
0.7129, just under the `TAU_HIGH=0.75` gate) below its resolution threshold. **This was caught
before shipping, not after** — the same discipline applied to the D-02 self-caught regression below.

**Fix applied, attempt 2 (shipped)**: reverted `ConceptIndex.match_token` to its original,
unmodified directional formula (mapper.py's calibration is untouched). Added a separate function,
`resolver.py::_symmetric_overlap`, used *only* to rank candidate packs against each other when
deciding the domain-resolution winner (`resolve_domain`'s `_rank_strength`/`_score_pack(...,
strength=_rank_strength)`) — the reported confidence number, and everything `mapper.py` consumes,
still comes from the original, unchanged directional scoring of whichever pack wins. This cleanly
separates "which pack wins" (where D-01 lives) from "how confident are we, numerically, and what do
we tell column-mapping" (a calibrated, independently-tested path this fix must never touch).

**Live instrumentation, final shipped version**:

```
Chinook    -> generic/saas   (unchanged winner — no pack legitimately fits a music-store schema)
Superstore -> generic/retail (was hpcl_supply_chain — genuine fix, winner flips)
```

**Full QA-engine re-validation (all 14 domains, before vs. after):** the 9 previously-correct
full-pipeline resolutions (HPCL Retail/Marketing/Pipeline/LPG/Supply Chain, CRM, Finance, HR,
Northwind) plus all 3 columns-only domains (Manufacturing, Logistics, SaaS) stayed at confidence
1.00 — **zero regressions**. Superstore flipped from the wrong pack (`hpcl_supply_chain`) to the
correct one (`retail`) — a genuine, real fix to the actual reasoning shown to a user. Chinook's
nominal winner (`saas`) did not change — there is no real vocabulary anywhere in a music-store
schema for any pack to win on legitimately — and, because confidence reporting reverts to the
original formula for whatever pack wins, Chinook's confidence is back to a nominal 1.00 (the
"honest confidence" secondary benefit from attempt 1 was **not** retained; it required exactly the
change that regressed `Shipping_Loss`). This is documented honestly as a partial fix, not overstated
— see `KNOWN_ISSUES.md` #2. `test_enterprise_knowledge_48.py::test_open_vocabulary_concepts_resolve`
re-confirmed passing after the revert.

## D-02 — headline-metric selection has no EKL preference (fixed, bounded, then tightened after a live self-caught regression)

**Root cause (from Phase 66A):** `studio_session/orchestrator.py::_headline_from_ranking` picked
the top-ranked metric by pure statistical importance score, with no tie-break preference for a
metric that resolves to an authored EKL KPI — so on ties, an unauthored raw measure (Ad Spend,
Record Count) could beat an authored one (Return On Ad Spend, Customer Lifetime Value) purely by
alphabetical luck, silently blocking every downstream risk/recommendation/decision enrichment for
that request.

**Fix applied**: `_ekl_preferred_headline()`, a scoped tie-break — when the leading candidates sit
within 15% of the top score, prefer whichever one resolves to an authored KPI via
`resolves_to_authored_kpi()` (new, a one-line wrapper reusing Phase 55A/55B's existing `_primary()`
resolution rule verbatim, so headline selection and enrichment eligibility can never independently
drift). Falls back to the prior, unmodified behavior whenever there's no available adapter, no
genuine tie, or nothing in the tied set resolves.

**A regression was found and fixed before shipping, not after.** The first version of this fix,
validated against the QA engine, silently broke HPCL Marketing: `Ad Spend` (+4.6% YoY) and
`Return On Ad Spend` (-4.6% YoY) were exactly tied (114.0 vs 114.0) on statistical score; the fix
swapped the headline to `Return On Ad Spend` (the authored one) — but the executive briefing's
opening sentence, *"Ad Spend rose 4.6% year-over-year — the movement leadership should focus on
first,"* is composed by a completely independent system (`analysis_planner/briefing.py`'s Phase 27
insight-prioritization, `prioritized_insights[0]`), which this fix does not and should not touch.
The result: a dashboard KPI card reading "Return On Ad Spend ↓4.6%" next to a briefing sentence
about Ad Spend rising — a genuine, live, cross-artifact contradiction, caught by the QA engine's own
`check_consistency` (score dropped 100% → 0% for Marketing) during this release's own validation
pass, *before* it shipped anywhere. **Fix**: added `_direction_conflicts()` — the tie-break now
skips any resolving candidate whose delta direction (materially positive vs. negative,
`_HEADLINE_DELTA_NEUTRAL = 0.5%`) conflicts with the default pick's, since the two independent
"important metric" systems (metric-intelligence ranking vs. Phase 27 insight-prioritization) can
already, structurally, name different metrics — swapping is only safe when doing so cannot flip
the reported sentiment. This is the correct scope boundary: reconciling the two systems fully would
be an architecture change (explicitly out of scope for RC1); refusing to swap into a contradiction
is a bounded, defensive guard on the fix already in hand.

**Full QA-engine re-validation, final version:**

| Domain | Before | After | Why |
|---|---|---|---|
| CRM | Record Count | **Customer Lifetime Value** | Genuine tie (68 vs ~62-68 range), CLV resolves, same direction as default — swap applied |
| HPCL Finance | Revenue | **Revenue Growth** | Genuine tie, Revenue Growth resolves, same direction — swap applied |
| HPCL Marketing | Ad Spend | Ad Spend (unchanged) | Tied with Return On Ad Spend, but **opposite direction** — guard correctly blocks the swap |
| HPCL LPG | Record Count | Record Count (unchanged) | Top score (68.0) beats the next candidate (48.0) by 29% — not a near-tie; correctly untouched |
| HR | Payroll Cost | Payroll Cost (unchanged) | The *only* tier-1 candidate — nothing to prefer instead |
| Chinook | Customer Count | Customer Count (unchanged) | 3 tied candidates, **none** resolve to an authored KPI even post-D-01 — correctly untouched |
| Superstore | Sales | Sales (unchanged) | Sales/Profit tied, but **neither** literal name matches `retail`'s authored KPI aliases — a naming gap, not a tie-break gap |

Consistency held at **100%** across all 11 full-pipeline domains, before, during (once caught), and
after. Traceability average: **36.4% → 54.5%**. Platform quality average: **88.1% → 91.1%**. Every
unresolved case above is a *different, specifically-diagnosed* reason (no genuine tie / sole
candidate / nothing resolves / naming gap) — none is "the fix didn't work," each is "the fix
correctly declined to act because acting would have been unjustified or unsafe." All four are
written up individually in `KNOWN_ISSUES.md` #1–2 with their own workarounds.

## Confirming the "reflect on all three artifacts" requirement

`studio_session/orchestrator.py::_build_canonical_analysis` computes `ca.metric` once (line ~364,
now via the fixed `_headline_from_ranking`), and the surface-injection step reads that single value
(`metric = ca.metric`, line ~478) to inject into presentation (`inject_presentation`), memo
(`inject_memo`), and dashboard (scrub) alike — this is Phase 59A's canonical-analysis architecture,
unmodified. Because both fixes live at that one shared computation, they apply identically to
Dashboard, Presentation, and Memo, and to every "Start with a business question" prompt regardless
of which of the 3 surfaces it targets (`BUSINESS_QUESTIONS[].surface` in `constants.ts`) — satisfying
the requirement with zero surface-specific code.

## Files changed (complete list)

- `services/backend/enterprise_knowledge/resolver.py` — `_symmetric_overlap` (new, ranking-only),
  `_rank_strength` (new), `_score_pack` (now accepts a `strength=` parameter so it can compute
  both the reported and ranking scores), `resolve_domain` (ranks candidates by `_rank_strength`,
  reports confidence from the original `_column_strength`) (D-01). Removed the now-unused
  `_explains` helper.
- `services/backend/enterprise_knowledge/index.py` — reverted to its original, unmodified state
  after attempt 1 was found to regress `mapper.py`; only a documentation note added to
  `match_token` pointing to where D-01's fix actually lives.
- `services/backend/studio_session/orchestrator.py` — `_headline_from_ranking`,
  `_ekl_preferred_headline` (new), `_direction_conflicts` (new), `_delta_sign` (new) (D-02); one
  call-site update passing `adapter=adapter`.
- `services/backend/narrative_enrichment/enrich.py` — `resolves_to_authored_kpi()` (new, thin
  wrapper over the existing `_primary()`).
- `services/backend/narrative_enrichment/__init__.py` — export the new function.
- `services/backend/qa_engine/runner.py` — one-line update so the QA harness's own headline
  computation reflects the same fix it's validating (`adapter=adapter` added to its
  `_headline_from_ranking` call).
- `services/backend/main.py` — version string `0.3.0` → `1.0.0` (`FastAPI(version=...)` and
  `/health`), to match this release tag.
- `services/backend/tests/test_rc1_stabilization.py` — new, 11 tests pinning both fixes' exact
  behavior (including the specific direction-conflict guard and the resolver's ranking-vs-reporting
  split), so a future change can't silently regress either.

No frontend files, no new modules, no architecture changes. 7 files touched (plus 1 new test
file), all backend, all additive/corrective to existing logic already documented as a defect.

## Regression

Executive QA Engine (`python -m qa_engine.run_all`), the reasoning-quality gate: 91.1% platform
average (was 88.1%), 100% consistency throughout, 54.5% traceability average (was 36.4%), zero
regressions across all 14 domains — detailed above and in `RELEASE_CHECKLIST.md`.

Full backend pytest suite (`docker exec aibi_backend python -m pytest -q`), run twice — once after
D-01's first (reverted) attempt, which caught the `Shipping_Loss` regression described above, and
once after the final, shipped fix: **the final run shows exactly the same 4 pre-existing,
order-dependent failures as the established baseline, 0 new** —
`test_dashboard_quality.py::test_northwind_quality_block`,
`test_executive_summary.py::test_northwind_executive_summary`,
`test_forecast_section.py::test_sql_pandas_parity_of_forecast_series`,
`test_forecast_section.py::test_northwind_forecast_coverage` — all `RuntimeError: no current event
loop in thread 'MainThread'`, all pre-existing Northwind forecast-path tests unrelated to this
release's changes. The new `tests/test_rc1_stabilization.py` (11 tests) also confirmed passing.
Backend restarted after the run to pick up the `main.py` version bump; `GET /health` confirmed
`{"status":"healthy","service":"backend","version":"1.0.0"}`.

## Docker / deployment

Live containers confirmed healthy (`aibi_backend`, `aibi_frontend`, `aibi_transformer`,
`aibi_forecasting` — all "Up"; `aibi_postgres`, `aibi_redis` — both "healthy"). `.env`/`.env.example`
confirmed byte-identical. All 4 buildable services' Dockerfiles confirmed present. A literal
from-scratch rebuild was not performed (not a git repository here; tearing down the live dev stack
would be a destructive, unauthorized action) — see `KNOWN_ISSUES.md` #6 and `RELEASE_CHECKLIST.md`.

## What was deliberately NOT done

- No architecture change to reconcile `metric_intelligence`'s ranking with `analysis_planner`'s
  independent insight-prioritization system — the direction-conflict guard sidesteps the
  contradiction it could cause without merging the two systems.
- No further resolver threshold changes beyond the one formula fix (e.g. raising `_MIN_CONFIDENCE`
  to push Chinook's 0.50 down to an honest "generic" fallback) — evaluated and consciously not
  applied, since that threshold gates every dataset in the platform and only 14 domains were
  validated against it this pass; see `KNOWN_ISSUES.md` #2.
- No knowledge-pack content authoring (e.g. adding "Sales"/"Profit" as `retail` aliases, or
  promoting `Payroll Cost`/`Record Count` to authored KPIs) — these are content changes to the 19
  packs, not code defects, and out of scope for a code-stabilization pass; tracked as v1.1 work in
  `KNOWN_ISSUES.md`.
- No frontend changes — confirmed unnecessary; the reported symptom's root cause was entirely
  backend-side.
- `HANDOVER/`, `NEW_ENGINEER.md`, `DOCUMENT_INDEX.md`, `PROJECT_STATUS.md` — untouched, per standing
  instruction from earlier this session to defer handover-doc updates until the 65A/65B/66A/RC1 arc
  is considered closed.

## Stop condition

Validation complete: both fixes traced to their exact Phase 66A root cause, re-validated live
before and after against real schemas, then against all 14 QA-engine domains with zero regressions
on previously-correct outcomes. **Two separate self-caught regressions**, both found by this
release's own full-suite validation and fixed before shipping rather than after: (1) D-02's first
draft swapped HPCL Marketing's headline into a metric moving opposite to the briefing's own
sentence — fixed with a direction-conflict guard; (2) D-01's first draft (changing
`ConceptIndex.match_token` directly) regressed a real, previously-passing column-to-KPI mapping
(Northwind logistics' `Shipping_Loss`) by coupling into `mapper.py`'s calibrated confidence
composition — fixed by rescoping the symmetric-overlap formula to a ranking-only function inside
`resolver.py`, leaving `match_token` and `mapper.py`'s calibration untouched. Both required a second
iteration; both are now covered by dedicated regression tests
(`tests/test_rc1_stabilization.py`) so they can't silently reappear. The "reflect on all three
artifacts" requirement is confirmed structurally satisfied via Phase 59A's canonical-analysis
architecture; the full backend pytest regression suite was run twice (once per D-01 iteration) and
the final run confirmed matching the established baseline; all 5 requested release documents
produced. No further action taken absent new instructions.
