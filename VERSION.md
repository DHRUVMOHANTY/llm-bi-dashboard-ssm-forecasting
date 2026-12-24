# VERSION.md

## Platform Version

**v1.0.0**

## Status

**Release Candidate (RC1)**

This is the first version-tagged snapshot of the platform. It is a stabilization release —
architecture frozen, no new features, no new intelligence engines, no new UI, no LLM integration —
built on top of the Phase 65A → 65B → 66A reasoning-quality arc. See `docs/archive/RC1_RELEASE_REPORT.md` for
the full audit narrative and `CHANGELOG_v1.0.0.md` for the itemized delta.

## Unreleased since this tag (2026-07-22)

Work completed since v1.0.0 was tagged — not yet bumped to a new version number, since that would
require also updating `services/backend/main.py`'s `version="1.0.0"` / `GET /health` response,
which is a code change out of scope for a documentation pass. Recommend cutting **v1.0.1** as the
next tag once that bump is made; until then, treat the items below as staged for release:

- Analytics Quality Sprint 1 (semantic integrity — fixed a real percent-scaling bug)
- Forecast fallback upgraded to Holt's damped trend
- Full Package vs. Single Artifact Consistency Audit (read-only; no divergence found in 6 of 8 layers checked)
- Dashboard UX Sprint (Smart KPI/Chart Picker) + KPI Picker Integration Fix (resolved a real "0 KPIs" bug plus two related defects)
- Workspace sort control, Studio quick-action tooltips
- Documentation cleanup (149 reports archived, `PROJECT_HANDOVER.md` created, all 11 permanent docs refreshed)

Full detail: `PROJECT_HANDOVER.md`, `CHANGELOG_v1.0.0.md` (dated entry below the v1.0.0 delta).

## Regression Status

Backend service version bumped `0.3.0` → `1.0.0` (`services/backend/main.py`) to match this tag.

Executive QA Engine (`services/backend/qa_engine/`, the reasoning-quality regression gate):
**91.1% platform average** across 11 full-pipeline domains (was 88.1% before this release's two
fixes), **100% consistency** (zero contradictions, held throughout), **54.5% traceability average**
(was 36.4%). Re-run any time via:

```
docker exec aibi_backend python -m qa_engine.run_all
```

Full backend pytest suite: see `docs/archive/RC1_RELEASE_REPORT.md` §Regression for this release's run — the
established baseline across every prior session this arc has been tracked is exactly 4
pre-existing, order-dependent `RuntimeError: no current event loop in thread 'MainThread'` failures
(all Northwind forecast-path tests, unrelated to this release's changes); the expected and required
outcome for this tag is the same 4, 0 new.

## Knowledge Packs

**18 fully authored packs** (all 9 required files: `ontology`/`kpis`/`dimensions`/`relationships`/
`business_rules`/`synonyms`/`glossary`/`narratives`/`_meta`), all under
`knowledge/organizations/generic/` — **corrected 2026-07-22**, verified directly against the
filesystem (previous count of 19 incorrectly included the `finance` reference stub below):

| Category | Packs |
|---|---|
| Industry-neutral | `crm`, `hr`, `logistics`, `manufacturing`, `marketing`, `retail`, `saas` |
| HPCL business units | `hpcl_asset_mgmt`, `hpcl_aviation`, `hpcl_esg_hse`, `hpcl_finance`, `hpcl_lpg`, `hpcl_pipeline`, `hpcl_procurement`, `hpcl_refinery`, `hpcl_retail`, `hpcl_supply_chain`, `hpcl_terminal` |

**Plus 1 incomplete reference stub:** `generic/finance` exists on disk but has only 2 of the 9
required files (`ontology.json`, `narratives.json`) — no `kpis.json`, so it cannot resolve KPIs or
back domain reasoning the way the 18 above do. It is not counted as an authored pack. Completing it
(or removing it if superseded by `hpcl_finance`) is a small, well-scoped future task.

## Supported Domains

13 domains named for this release's audit, all covered by the Executive QA Engine (11 at the full
real-pipeline tier, 3 at the lighter columns-only tier pending an authored sample dataset — see
`KNOWN_ISSUES.md` #4):

| Domain | Tier | Resolved pack | Confidence |
|---|---|---|---|
| HPCL Retail | full | hpcl_retail | 1.00 |
| HPCL Marketing | full | marketing | 1.00 |
| HPCL Pipeline | full | hpcl_pipeline | 1.00 |
| HPCL LPG | full | hpcl_lpg | 1.00 |
| HPCL Supply Chain | full | hpcl_supply_chain | 1.00 |
| CRM | full | crm | 1.00 |
| HPCL Finance | full | hpcl_finance | 1.00 |
| HPCL HR | full | hr | 1.00 |
| Northwind | full | retail (generic) | 1.00 |
| Superstore | full | retail (generic) | 1.00 |
| Chinook | full | saas (nominal — see Known Issue #2) | 1.00 |
| HPCL Logistics | columns-only | logistics | 1.00 |
| Manufacturing | columns-only | manufacturing | 1.00 |
| SaaS | columns-only | saas | 1.00 |

## Docker Support

6 services (`docker-compose.yml`): `backend` (FastAPI, port 8000), `frontend` (Next.js 14, port
3000), `transformer` (LLM copywriting, GPU, port 8001), `forecasting` (Mamba SSM, GPU, port 8002),
`postgres` (postgres:15-alpine, port 5432), `redis` (redis:7-alpine, port 6379). All 6 confirmed
running/healthy at time of this tag. `.env`/`.env.example` confirmed byte-identical.

## Deployment Status

Validated in place (live container health, static compose/Dockerfile/env consistency). **Not**
validated: a literal from-scratch `docker compose up --build` from a fresh clone (this working
directory is not currently a git repository, and tearing down the live 29-hour dev stack to rebuild
was avoided as an unauthorized destructive action — see `KNOWN_ISSUES.md` #6). Recommend running
that validation in CI or a scratch environment before any external v1.0.0 distribution.
