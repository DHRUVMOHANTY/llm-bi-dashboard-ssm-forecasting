# Known Issues — v1.0.0 Release Candidate

Every issue below was found by direct instrumentation of the real pipeline (or, where noted, of
real prior-phase reports), not inferred or estimated. Severity/Impact/Workaround/Planned-version
are given for each so a release manager can triage without re-deriving the root cause.

**Last updated:** 2026-07-22 — issues 1–7 are from the original RC1 audit; issues 8–12 were added
from the 2026-07-22 session's Full Package Audit and Dashboard UX Sprint findings (see
`PROJECT_HANDOVER.md` for the full narrative). Issue 11 is resolved and kept for the audit trail.

---

## 1. Headline metric selection has no EKL preference outside near-ties (residual D-02)

| | |
|---|---|
| **Severity** | Medium |
| **Impact** | On datasets where the top-ranked metric sits clearly ahead of the next candidate (not within ~15% of it), or where only one metric reaches strategic tier at all, the headline can still be an unauthored raw measure, silently blocking Phase 65A/65B's risk/recommendation/decision enrichment for that request. Confirmed still present on: **HPCL LPG** (Record Count wins by 29%+ over the next candidate — not a near-tie, so the RC1 tie-break correctly does not intervene), **HR** (Payroll Cost is the *only* tier-1 candidate — there is nothing to prefer instead), **Chinook** (3 tied candidates, but none of them resolve to an authored KPI even after D-01's confidence fix — the domain match itself is too weak to back any of them), **Superstore** (Sales vs Profit are tied, but *neither* literal name matches `generic/retail`'s authored KPI vocabulary — a naming/alias gap, not a tie-break gap). |
| **Workaround** | None at the code level. For HR/LPG-style packs, authoring the dominant raw measure (`Payroll Cost`, `Record Count`) as a recognized KPI concept in that pack's `kpis.json` would let the *existing*, unmodified tie-break logic pick it up with zero further code change. For Superstore-style naming gaps, adding `"Sales"`/`"Profit"` as aliases of `generic/retail`'s `revenue`/`profit` concepts would do the same. |
| **Planned version** | v1.1 — bundled with a knowledge-pack content pass across the packs identified here, not a code change. |

## 2. EKL domain resolution still nominally wrong on Chinook, at full (unreduced) confidence (residual D-01)

| | |
|---|---|
| **Severity** | Low-Medium |
| **Impact** | Chinook (a digital music store, no dedicated pack) still nominally resolves to `saas`, at confidence **1.00**. An earlier draft of this release's resolver fix cut that confidence to an honest 0.50 (by changing `ConceptIndex.match_token`'s formula directly) — but that same change also regressed a real, previously-passing column-to-KPI mapping elsewhere (Northwind logistics' `Shipping_Loss` → `shipment_loss_rate`, caught by this release's own full pytest regression run), because `match_token` also backs `mapper.py`'s calibrated column-mapping confidence. The shipped fix instead scopes the symmetric-overlap correction to a ranking-only function inside `resolver.py` (`_symmetric_overlap`/`_rank_strength`) — this still fixes the more severe half of D-01 (which pack *wins*: confirmed via Superstore flipping from the wrong pack to the correct one), but the *reported confidence number* for whichever pack wins still comes from the original, unchanged formula — so Chinook's nominal 1.00 is unchanged from before this release. Practically: as documented in Known Issue #1, none of Chinook's tied headline candidates actually resolve to an authored SaaS KPI post-D-02-fix, so **no fabricated SaaS-specific narrative is actually produced** for Chinook today — the domain *label and confidence number* shown are still misleading, even though no wrong content follows from it. |
| **Workaround** | None. Chinook has no dedicated "digital media retailer" pack; until one exists, or domain-confidence reporting itself is recalibrated in a way that doesn't also touch `mapper.py`'s per-column composition (a genuinely harder problem than it first appears — see `docs/archive/RC1_RELEASE_REPORT.md`'s account of the two-attempt fix), the honest fallback would be `generic` with a "no confident domain match" signal instead of naming a specific (wrong) pack at full confidence. |
| **Planned version** | v1.1 — proposed alongside a dedicated "Resolver Precision Hardening" phase (as Phase 66A originally recommended). That phase should also address the confidence/mapping-calibration coupling this release discovered: `confidence.compose()`'s `domain_confidence` factor and `resolve_domain()`'s reported confidence are currently the same number, but they may need to be decoupled (a domain can legitimately be "the best guess, low trust" while a specific column's own evidence — an exact alias, a tight token match — is independently strong). That is a calibration-design change, not a one-line fix, and needs its own re-validation against all 18 fully-authored packs' own sample data. |

## 3. One-shot presentation path (`/api/generate/presentation`) unaffected by this release

| | |
|---|---|
| **Severity** | Medium |
| **Impact** | As documented since `PROJECT_STATUS.md` §4 and reconfirmed unchanged this session: the older `schema_assembler/pipeline.py::generate_presentation_from_df` path shares nothing below `run_semantic_parse` with the Studio PACKAGE path. It does not call `plan_story()`/`apply_story_plan()`/`inject_focal_beats()`, and — because this release's D-01/D-02 fixes live entirely in `studio_session/orchestrator.py` (the Studio PACKAGE path's exclusive module) — this path also does **not** benefit from either fix. A presentation generated through this older endpoint on a non-retail domain still has the pre-fix domain-resolution and headline-selection behavior. |
| **Workaround** | Use the Studio (`/api/studio*`) flow for any request that needs domain-aware reasoning — this is already the platform's primary, richer path per `PROJECT_STATUS.md`. |
| **Planned version** | Unscheduled — this is a pre-existing implementation gap (not a regression), first documented before this release, and wiring the newer intelligence into the one-shot path is an architecture-touching change explicitly out of scope for an RC1 stabilization pass. |

## 4. Manufacturing / Logistics / SaaS have no authored sample dataset

| | |
|---|---|
| **Severity** | Low |
| **Impact** | These 3 of the 13 RC1-named domains are validated at Phase 66A's lighter "columns-only" tier (domain resolution + risk/recommendation-engine wiring against a representative column list pulled from each pack's own `kpis.json`) rather than a full pipeline run. Driver quality, forecast quality, narrative completeness, and consistency checks require real query results and are not exercised for these three. |
| **Workaround** | None needed for correctness (no known defect) — this is a coverage gap, not a quality issue. All 3 score 100% on every check that IS applicable at their tier. |
| **Planned version** | v1.1 — generate a synthetic sample CSV for each (the same technique `data/gen_synthetic_datasets.py` already used for the other 10 full-pipeline HPCL/generic domains), promoting all 13 named domains to full-tier coverage. |

## 5. `PROJECT_STATUS.md` documentation currency — PARTIALLY RESOLVED 2026-07-22

| | |
|---|---|
| **Severity** | Low |
| **Impact** | `PROJECT_STATUS.md` §1–§5 (runtime architecture, backend pipeline, frontend, the two presentation paths, completed-phases table) is still a Phase-50-era snapshot — rewriting it fully would duplicate `SYSTEM_ARCHITECTURE_V2.md`, the intended current-architecture reference. |
| **Resolution (2026-07-22)** | The file now carries an explicit scope banner at the top routing readers to `SYSTEM_ARCHITECTURE_V2.md` (architecture) and `PROJECT_HANDOVER.md` (current work) for anything past Phase 50, plus a new §5.5 status addendum (milestones/priorities). §6 "Known open threads" was spot-checked against the current codebase: the "EKL embeddings still on `NullEmbeddingProvider`" and "no real HPCL knowledge packs authored yet" lines were both confirmed stale and corrected in place (18 packs authored; `RealEmbeddingProvider` is the live default). A reader is no longer at risk of under-estimating the platform's domain-reasoning depth from this file alone. |
| **Workaround** | For anything not covered by the new addendum: `docs/archive/PHASE_65A_DOMAIN_INTELLIGENCE_REPORT.md`, `docs/archive/PHASE_65B_BUSINESS_REASONING_ENGINE_REPORT.md`, `docs/archive/PHASE_66A_EXECUTIVE_QA_REPORT.md`, and `docs/archive/RC1_RELEASE_REPORT.md` remain the full-detail sources. |
| **Planned version** | Remaining work (a full §1–§5 rewrite) is optional, not urgent — `SYSTEM_ARCHITECTURE_V2.md` already serves that purpose. Revisit only if `SYSTEM_ARCHITECTURE_V2.md` itself is ever deprecated. |

## 6. No full from-scratch Docker rebuild validated this release

| | |
|---|---|
| **Severity** | Low |
| **Impact** | This release's Docker validation was static (compose file structure, Dockerfile presence, `.env`/`.env.example` parity, live container health) rather than a literal `docker compose down && docker compose up --build` from a fresh clone. The working directory is not currently a git repository, so a literal fresh clone isn't possible without first initializing one; a full teardown-and-rebuild of the live 29-hour dev stack was avoided as a destructive action outside this session's authorization. |
| **Workaround** | Run `docker compose up --build` from a genuinely fresh checkout (or scratch VM/CI runner) before tagging v1.0.0 for external distribution. |
| **Planned version** | Recommend before v1.0.0 GA tag; not blocking for an internal RC1. |

## 7. Frontend visual QA not re-run this release

| | |
|---|---|
| **Severity** | Low |
| **Impact** | Layout/whitespace/clipping/chart-selection defects were audited and fixed in Phase 60A/60B; this release touched zero frontend files, so regression risk there is low, but a fresh exhaustive live-screenshot pass across all 13 named domains was not re-executed as part of this RC1 (a live health check confirming `localhost:3000` responds `200` was performed instead). |
| **Workaround** | None needed absent a specific reported symptom — recommend a spot-check before external distribution if time allows. |
| **Planned version** | v1.1, bundled with the synthetic-dataset generation in Known Issue #4 so all 13 domains get a fresh visual pass at once. |

---

## 8. Forecast transparency — model label always says "Mamba SSM"

| | |
|---|---|
| **Severity** | Low (cosmetic — the forecast numbers themselves are correct) |
| **Impact** | `analytic_artifact/metadata.py` hardcodes `MODEL_DISPLAY = "Mamba SSM"` and every forecast schema's `model` field is stamped with that constant, regardless of which model actually ran. The real model (`mamba` / `gru_fallback` / `damped_trend_fallback` / `unavailable`) is tracked internally (`connector_forecasting/models.py`) but never reaches the UI label. Confirmed still true 2026-07-22 by direct grep against the current code. On short-series datasets that fall back to Holt's damped trend (see Known Issue-adjacent work: the 2026-07 forecast fallback fix), the UI can say "Mamba SSM" while a statistical fallback actually produced the numbers. |
| **Workaround** | None at the UI level today. `ForecastWidget.tsx` does show `'GRU fallback'`/`'Statistical fallback'` in the one code path that reads `liveResult.mamba_available` directly — the mislabeling is specifically in the persisted-schema path (`schema.model`), which always carries the hardcoded constant. |
| **Planned version** | Unscheduled — surface the real model name from `connector_forecasting/models.py` through `analytic_artifact/metadata.py` to the persisted schema. Small, well-scoped fix; see `PROJECT_HANDOVER.md` Open Items. |

## 9. Story Thesis is sourced from the rendered surface, not the Canonical Decision Package

| | |
|---|---|
| **Severity** | Low — architectural, not a correctness defect |
| **Impact** | Story Thesis is currently generated from whichever surface happens to be available first rather than derived directly from the Canonical Decision Package. Confirmed by the 2026-07-22 Full Package vs. Single Artifact Audit as the one layer where a full-package build and a standalone build can produce different wording for the same underlying decision — never different facts, just potentially different phrasing. |
| **Workaround** | None needed for correctness — no known instance of a factually wrong thesis. |
| **Planned version** | Unscheduled — classified as an architectural improvement (re-source from the Canonical Decision Package), not a bug fix. See `PROJECT_HANDOVER.md` Open Items / Recommended Next Priorities #1. |

## 10. Governance quarantine contagion — policy decision needed, not yet a defect

| | |
|---|---|
| **Severity** | Undetermined — pending a product decision on intended behavior |
| **Impact** | When governance flags one surface inside a full-package build, the quarantine currently propagates package-wide rather than scoping to the surface that triggered it. Found by the 2026-07-22 audit; no code changed pending a decision on whether package-wide quarantine is the intended conservative policy or over-broad. |
| **Workaround** | N/A until the policy question is resolved. |
| **Planned version** | Unscheduled — requires a governance policy RFC before any code change. See `PROJECT_HANDOVER.md` Open Items / Recommended Next Priorities #2. |

## 11. KPI Picker Integration — RESOLVED 2026-07-22

| | |
|---|---|
| **Severity** | Was Medium (picker reported "0 KPIs Available" while the dashboard rendered correctly) |
| **Resolution** | Fixed and regression-validated live against real dashboard IDs across 8 named domains this session. Root cause: the picker's only data source was the volatile in-memory `_SEM_DASHBOARDS` cache, never the dashboard's own persisted schema. Fix: `_resolve_dashboard_source` / `_picker_baseline_from_schema` / `_config_from_dataset_id` in `api/dashboard.py` — a canonical, schema-derived baseline that can never be empty as long as the dashboard itself renders, plus best-effort cache enrichment. The same root cause also caused `insert-kpi`/`insert-chart` 400s and a cross-dashboard filter-recompute bug returning the wrong dashboard's KPIs — both fixed in the same pass (`_recompute_widgets_by_metric`, ID-preserving recompute). |
| **Kept here for the audit trail** | Listed as resolved rather than removed so a future reader searching Known Issues history can confirm this was found, root-caused, and closed — not silently dropped. Full detail: `docs/archive/INDEX.md` groups 22/23, `PROJECT_HANDOVER.md` work log §7. |

## 12. Package repair symmetry — not yet audited

| | |
|---|---|
| **Severity** | Unknown — no audit performed yet |
| **Impact** | Whether repair/regeneration logic for a full package (dashboard + presentation + memo generated together) is symmetric with repairing a standalone artifact has not been checked. Natural follow-on to the Full Package vs. Single Artifact Consistency Audit, which covered generation but not repair. |
| **Workaround** | N/A — no known defect, just an unaudited area. |
| **Planned version** | Unscheduled. See `PROJECT_HANDOVER.md` Open Items. |
