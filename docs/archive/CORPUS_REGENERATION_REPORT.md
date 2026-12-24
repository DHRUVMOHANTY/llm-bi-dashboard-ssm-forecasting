# Corpus Regeneration Report — Sprint 2, Work Item 3/5

## What was regenerated

Only the 14 canonical domains (`analytics_evaluation.dashboard_loader.CANONICAL_DOMAINS`, the same
list `qa_engine.run_all` and every prior phase's benchmark already treats as the platform's
supported-domain set) were regenerated, through the live conversational pipeline
(`create_session` → `apply_message("Generate an executive dashboard")` → `persist`) with all four
Sprint 2 fixes active. No historical fixture (Formula 1, Olist, DVD Rental, Gate Traffic, Telco
Churn, CarDekho, AdventureWorks, and the other ~75 non-canonical dashboards accumulated across
every prior phase) was touched — several of those datasets' original connector configs/source
files are no longer confirmed reachable, and the mission explicitly asked not to regenerate them.

## Dashboard-ID collision, fixed (Work Item 3)

Root cause: `query_dashboard/builder.py` built `dashboardId` as `f"sem-{_slug(model.name)[:12]}-
{profile.level}"`, where `model.name` is the dataset's file path. Truncating to 12 characters
collapses every `hpcl_*` CSV to the identical slug `app_data_hpc` — confirmed live: generating
Pipeline then LPG then Supply Chain in sequence overwrote the SAME file three times.

Fix: reused `schema_assembler.presentation_builder.safe_dataset_slug()` — the platform's own
existing, already-tested collision-resistant scheme (Phase 30.5/30.6: readable basename + a short
SHA1 hash of the full path) — rather than inventing a second one. `dashboardId` construction is
the only line changed; the on-disk filename is derived directly from it
(`api/dashboard.py::_save_dashboard`), so fixing the id fixes the file collision too.

**Backward compatible**: only newly-generated dashboards get the new id scheme. Existing persisted
files keep whatever id is already in their JSON and load exactly as before — `api/dashboard.py`'s
registry loader keys purely on whatever `dashboardId` value is present in the file; it doesn't
recompute or validate it.

**Verified live** — regenerating all four previously-colliding domains in one sequence now produces
four distinct files, no overwrites:

| Domain | New file |
|---|---|
| Pipeline | `sem-hpcl-pipeline-da-7e86fd-medium.json` |
| LPG | `sem-hpcl-lpg-data-196030-medium.json` |
| Supply Chain | `sem-hpcl-supply-chai-5056b2-medium.json` |
| Manufacturing | `sem-manufacturing-da-25852d-medium.json` |

## The 14-dashboard fresh corpus

Regenerated in one pass at cutoff `2026-07-19T16:08:27Z`; every file confirmed `schemaVersion:
"2.0"` and a real, populated headline (see `SPRINT2_BEFORE_AFTER.md` for the full headline table).
Notably, retail/marketing/finance/hr — which Executive Quality Sprint 1 and the Evaluator
Validation Sprint both found hitting a pre-existing, unrelated intent-misclassification bug
(routing to a simpler, non-executive dashboard type with no headline/decisionLayer at all) — all
produced a full, correct executive schema this time. Not something this sprint targeted or can
confidently claim credit for (the underlying intent-classification issue was never touched); noted
as a welcome, unexplained improvement rather than a verified fix.

| Domain | Fresh file |
|---|---|
| chinook | `sem-chinook-2f3dbf-medium.json` |
| crm | `sem-crm-data-b9de55-medium.json` |
| finance | `sem-hpcl-finance-dat-719890-medium.json` |
| lpg | `sem-hpcl-lpg-data-196030-medium.json` |
| pipeline | `sem-hpcl-pipeline-da-7e86fd-medium.json` |
| retail | `sem-hpcl-retail-data-700526-medium.json` |
| supply_chain | `sem-hpcl-supply-chai-5056b2-medium.json` |
| hr | `sem-hr-data-423465-medium.json` |
| logistics | `sem-logistics-data-47dd0e-medium.json` |
| manufacturing | `sem-manufacturing-da-25852d-medium.json` |
| marketing | `sem-marketing-data-5a3d4e-medium.json` |
| northwind | `sem-northwind-90228e-medium.json` |
| saas | `sem-saas-data-d001ad-medium.json` |
| superstore | `sem-superstore-20dc41-medium.json` |

## A methodological note, disclosed for reproducibility

`analytics_evaluation.dashboard_loader.generate_dashboard_for_domain()` (Phase 70's own helper)
returns the FIRST file in a full alphabetical registry scan that classifies to the requested
domain — not necessarily the file it just created. Because this session's own extensive prior
testing left several older, stale files on disk that still classify to these same domains (e.g. an
old `sem-app_data_hpc-medium.json` for LPG), naively trusting that helper's return value under-
reported this sprint's own regeneration success (it kept returning the stale file). The table above
was built by cross-checking file `mtime` against the exact regeneration-run cutoff, not by trusting
the helper's return value — every file listed was independently confirmed newly-created at that
timestamp with the fixes active.

## Fresh vs. Legacy — never merged

Per Work Item 5's explicit instruction, every benchmark in `SPRINT2_BEFORE_AFTER.md` reports the
14-dashboard Fresh Corpus and the 92-dashboard Legacy Corpus (everything else currently in
`data/dashboards/`, including both genuinely historical files and this session's own earlier test
artifacts) as two separate tables — at no point are they averaged or combined into one number.
