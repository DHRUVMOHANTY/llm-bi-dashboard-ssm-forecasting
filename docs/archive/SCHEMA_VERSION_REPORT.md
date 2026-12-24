# Schema Version Report — Sprint 2, Work Item 4

## Problem

The Evaluator Validation Sprint's corpus integrity audit found **81/81** persisted dashboards (100%)
had no version marker of any kind — no `schemaVersion`, no build/generation marker, no timestamp
field, no engine version. The only way to tell which pipeline generation produced a given file was
to reverse-engineer the filesystem's own `mtime`, which both that sprint and Executive Quality
Sprint 1 had to do manually to separate "fresh" from "stale" dashboards for benchmarking — an
unreliable, unrepeatable proxy (mtime survives file copies, backups, and container rebuilds in ways
that don't reflect when the schema was actually generated).

## Fix

Four fields added at dashboard-schema construction time (`query_dashboard/builder.py`, the single
place `dashboardId` and every other top-level schema field are assembled):

| Field | Value this sprint | Purpose |
|---|---|---|
| `schemaVersion` | `"2.0"` | Structural shape of the schema contract itself — bump when fields are added/removed/renamed |
| `generationVersion` | `"sprint2"` | Which pipeline revision produced this dashboard — bump per sprint/release |
| `generatedTimestamp` | ISO-8601 UTC, e.g. `"2026-07-19T15:36:53.787764+00:00"` | Exact generation instant, independent of filesystem mtime |
| `engineVersion` | `"1.0.0"` | Matches the existing FastAPI app/`/health` version already declared in `main.py` |

## Additive, backward-compatible by construction

- Only the schema-CONSTRUCTION site was touched — nothing in the LOADING path
  (`api/dashboard.py::_load_registry`) was changed. That loader keys purely on the presence of a
  `dashboardId` field; it has no required-field validation and does not reject or alter a dashboard
  for lacking any of these four new keys.
- No existing field was renamed, removed, or repurposed.
- Verified live: an older dashboard (any file predating this sprint) still loads and serves
  normally — `_load_registry()`'s only precondition (`dashboardId` present) is unaffected, and every
  consumer of the dashboard schema already reads fields via `dict.get(...)`, which returns `None`
  gracefully for a field that isn't there.

## Verification

Live regeneration, CRM domain, immediately after the fix:

```
dashboardId       = sem-crm-data-b9de55-medium
schemaVersion     = 2.0
generationVersion = sprint2
generatedTimestamp = 2026-07-19T15:36:53.787764+00:00
engineVersion     = 1.0.0
```

All 14 canonical-domain dashboards regenerated for Work Item 5 confirmed carrying
`schemaVersion: "2.0"`. Targeted regression (`test_query_dashboard.py`, `test_dashboard_quality.py`,
`test_cross_dataset_30_6.py`, `test_root_cause_30_5.py`) and the full backend suite both pass
unchanged (same 4 pre-existing baseline Northwind failures, 0 new).

## What this enables going forward (not built this sprint — noted for future use)

With every NEWLY generated dashboard now self-describing its generation, a future evaluation run
can split fresh-vs-legacy by `generationVersion`/`generatedTimestamp` directly instead of the
mtime-based heuristic this sprint and the Evaluator Validation Sprint both had to use — a more
reliable foundation for exactly the "never merge fresh and legacy" discipline Work Item 5 requires,
once enough of the corpus has been regenerated under this scheme to make it the primary signal.
