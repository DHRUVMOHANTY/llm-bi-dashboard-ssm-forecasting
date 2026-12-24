# RC1 Release Checklist — v1.0.0

Scope discipline for this pass: **freeze architecture.** No new features, no new intelligence
engines, no new UI redesign, no LLM integration. The only code changes are two bounded, verified
fixes to defects that Phase 66A had already found, root-caused, and documented but left unfixed
(D-01 domain-resolution false positives, D-02 headline-metric EKL blindness) — both scoped exactly
to their prior root-cause analysis, both re-validated against all 14 QA domains with a full
regression re-run, zero speculative changes beyond that. See `RC1_RELEASE_REPORT.md` for the full
narrative and `KNOWN_ISSUES.md` for everything intentionally left unfixed.

---

## Architecture

- [x] No architecture changes made. Confirmed by diff scope: 5 backend files touched
      (`enterprise_knowledge/index.py`, `studio_session/orchestrator.py`,
      `narrative_enrichment/enrich.py` + `__init__.py`, `qa_engine/runner.py`), zero new modules,
      zero new engines, zero frontend files touched.
- [x] Single-source-of-truth invariant preserved: `CanonicalExecutiveAnalysis.metric` (Phase 59A)
      remains the one value read by dashboard/presentation/memo injection
      (`studio_session/orchestrator.py` — `inject_presentation`, `inject_memo`, dashboard scrub all
      read the same `ca.metric`/`metric` local at line ~478). The D-02 fix improves what value that
      single source computes; it does not add a second path.
- [x] Two independent presentation-generation paths (Studio PACKAGE vs. one-shot
      `/api/generate/presentation`) remain as documented in `PROJECT_STATUS.md` §4 — this pass
      touched only the Studio PACKAGE path (`studio_session/orchestrator.py`), consistent with
      Phase 65A/65B's own scope. The one-shot path's gap is unchanged and re-documented in
      `KNOWN_ISSUES.md`.

## Regression

- [x] Resolver fix (D-01) re-validated live against Chinook + Superstore's real schemas before and
      after, plus all 14 QA-engine domains (11 full-pipeline + 3 columns-only) — zero domains that
      were previously resolving correctly changed outcome. **A first version of this fix (changing
      `ConceptIndex.match_token` directly) was caught by this release's own full pytest run
      regressing a real, previously-passing column-to-KPI mapping** (Northwind logistics'
      `Shipping_Loss`) — fixed by rescoping the symmetric-overlap correction to a ranking-only
      function inside `resolver.py`, leaving `match_token`/`mapper.py`'s calibration untouched. See
      `RC1_RELEASE_REPORT.md` for the full account. Net effect: Superstore's wrong-domain match is
      genuinely fixed (winner flips `hpcl_supply_chain` → `retail`); Chinook's confidence-honesty
      improvement from the first draft was not retained (see `KNOWN_ISSUES.md` #2).
- [x] Headline tie-break fix (D-02) re-validated against all 14 QA-engine domains — traceability
      improved 36.4% → 54.5%, platform average 88.1% → 91.1%, **consistency check held at 100%
      throughout** (a mid-fix draft briefly regressed HPCL Marketing's consistency to 0% by
      swapping to an oppositely-trending tied metric; caught before shipping, fixed with a
      direction-conflict guard — see `RC1_RELEASE_REPORT.md`).
- [x] Full backend pytest suite — confirmed matching the established baseline: exactly the same 4
      pre-existing, order-dependent Northwind event-loop failures, 0 new (run twice — see
      `RC1_RELEASE_REPORT.md` §Regression for why). New `tests/test_rc1_stabilization.py` (11
      tests) also passing.

## Docker

- [x] All 6 services running and healthy at time of audit: `aibi_backend`, `aibi_frontend`,
      `aibi_transformer`, `aibi_forecasting` (all "Up"), `aibi_postgres`, `aibi_redis` (both
      "healthy" per Docker healthcheck).
- [x] `docker-compose.yml` references a `Dockerfile` under each of the 4 buildable services
      (`services/backend`, `services/frontend`, `services/transformer`, `services/forecasting`) —
      confirmed all 4 exist.
- [x] `.env` and `.env.example` are byte-identical (`diff` clean) — a fresh checkout that copies
      `.env.example` → `.env` gets a working configuration, no undocumented required variable.
- [ ] **Full `docker compose down && docker compose up --build` from a truly fresh clone was NOT
      executed this session.** This working directory is not a git repository (no `git init` has
      been run here), so a literal "fresh clone" is not possible without first initializing one —
      and tearing down the current 29-hour-old running stack to rebuild from scratch is a
      destructive action on the user's active dev environment that wasn't explicitly authorized.
      Static validation (compose file, Dockerfiles, env parity, live health checks) was performed
      instead. **Recommend running an actual from-scratch build in CI or a scratch VM before
      tagging v1.0.0** — this is the one checklist item this pass could not close out directly.

## Frontend

- [x] `localhost:3000` responds `200` (live health check this session).
- [x] No frontend source files were touched this session — the layout/whitespace/clipping defects
      found and fixed in Phase 60A/60B (`DashboardRenderer`/`sortSectionLayout`, presentation text
      rewrites, empty-state guards) are unaffected by this pass's backend-only changes.
- [ ] A fresh, exhaustive live-screenshot re-audit of chart selection / layout / clipping across
      all 13 named domains was **not** re-run this session (last done in Phase 60A/60B). Given zero
      frontend code changed, risk of regression there is effectively zero, but this is a
      point-in-time judgment, not a re-measurement — see `KNOWN_ISSUES.md`.

## Backend

- [x] Version bumped to `1.0.0` as part of this release (`main.py`); backend restarted and
      `GET /health` reconfirmed responding `{"status":"healthy","service":"backend","version":
      "1.0.0"}`. `VERSION.md` is the source of truth going forward.
- [x] The Executive QA Engine (`services/backend/qa_engine/`, built Phase 66A) re-run against all
      14 domains as this release's regression gate for reasoning quality — see scorecard below.
- [x] `resolves_to_authored_kpi()` (new, `narrative_enrichment/enrich.py`) is a thin wrapper over
      the existing `_primary()` resolution rule (Phase 55A/55B) — reused, not reimplemented, so
      headline selection and enrichment eligibility can never drift apart.

## Knowledge Packs

- [x] 19 authored packs confirmed present under `knowledge/organizations/generic/`: crm, finance,
      hpcl_asset_mgmt, hpcl_aviation, hpcl_esg_hse, hpcl_finance, hpcl_lpg, hpcl_pipeline,
      hpcl_procurement, hpcl_refinery, hpcl_retail, hpcl_supply_chain, hpcl_terminal, hr, logistics,
      manufacturing, marketing, retail, saas.
- [x] Domain-resolution fix (D-01) re-validated against every pack's own scoring path via the QA
      engine's full run — no previously-correct pack resolution changed.
- [ ] 3 of the 13 RC1-named domains (Manufacturing, Logistics, SaaS) still have no authored sample
      dataset — validated at the lighter EKL-resolution-only tier since Phase 66A. Unchanged this
      session; tracked in `KNOWN_ISSUES.md`.

## Deployment

- [x] Live containers healthy; `.env`/`.env.example` parity confirmed (see Docker above).
- [ ] No CI pipeline was inspected/validated this session (out of scope — no CI config changes
      requested, none found referenced in the repo tree at root).

## Documentation

- [x] `RELEASE_CHECKLIST.md`, `KNOWN_ISSUES.md`, `CHANGELOG_v1.0.0.md`, `VERSION.md`,
      `RC1_RELEASE_REPORT.md` produced (this pass).
- [x] Per explicit standing instruction from earlier this session, `HANDOVER/`, `NEW_ENGINEER.md`,
      and `DOCUMENT_INDEX.md` were **not** touched.
- [ ] `PROJECT_STATUS.md` is stale (last reviewed 2026-07-01, predates Phase 51's 19 authored EKL
      packs and Phases 52–66A entirely) — not updated this session (out of scope; not one of RC1's
      5 named deliverables), flagged in `KNOWN_ISSUES.md` as a documentation-currency gap.

## Performance

- [ ] No new performance benchmark was run this session. Last measured figure (Phase 56A): cold
      start ~9–10s with pre-warm on worker startup. Not re-verified; carried forward as historical,
      not re-confirmed current.

## Presentation / Dashboard / Memo

- [x] All three surfaces confirmed to read the single canonical `ca.metric` (Phase 59A
      architecture) — the D-01/D-02 fixes therefore apply uniformly to Dashboard, Presentation, and
      Memo simultaneously, and to every "Start with a business question" quick-start prompt in AI
      Studio regardless of which of the 3 surfaces it targets, satisfying this release's explicit
      "reflect on all three artifacts" requirement without any surface-specific code change.
- [x] Re-confirmed via the QA engine's `sample_recommendation`/`sample_risk`/`sample_briefing`
      fields that recommendation/risk/briefing text remains fully populated, evidence-backed, and
      contradiction-free (consistency check 100%) on every domain after the fix.

---

## Post-fix scorecard snapshot (11 full-pipeline domains)

| Dataset | Domain | Conf. | Headline Metric | Traceability | Overall |
|---|---|---|---|---|---|
| HPCL Retail | hpcl_retail | 1.00 | Revenue | 100% | 100% |
| HPCL Marketing | marketing | 1.00 | Ad Spend (unchanged — safe, see below) | 0% | 85.7% |
| HPCL Pipeline | hpcl_pipeline | 1.00 | Maintenance Cost | 100% | 100% |
| HPCL LPG | hpcl_lpg | 1.00 | Record Count (unchanged — no genuine tie) | 0% | 85.7% |
| Supply Chain | hpcl_supply_chain | 1.00 | Carrying Cost | 100% | 100% |
| CRM | crm | 1.00 | **Customer Lifetime Value** (was Record Count) | 100% | 97.9% |
| Finance | hpcl_finance | 1.00 | **Revenue Growth** (was Revenue) | 100% | 100% |
| HR | hr | 1.00 | Payroll Cost (unchanged — sole tier-1 candidate) | 0% | 85.7% |
| Northwind | retail | 1.00 | Revenue | 100% | 100% |
| Chinook | saas (unchanged nominal winner) | 1.00 (unchanged — see `KNOWN_ISSUES.md` #2) | Customer Count (unchanged — nothing resolves) | 0% | 80.0% |
| Superstore | **retail** (was hpcl_supply_chain) | 1.00 | Sales (unchanged — naming gap, not tie-break) | 0% | 66.7% |

**Platform average: 91.1%** (was 88.1%). **Traceability average: 54.5%** (was 36.4%). **Consistency:
100%** throughout (unchanged — zero contradictions found or introduced). Bold = changed by this
release's fixes.
