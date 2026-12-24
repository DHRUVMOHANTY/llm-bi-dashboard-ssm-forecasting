# KPI Picker Trace

Mission: KPI Picker Integration Fix. Covers Steps 1–2 — where did the Picker get its KPI data,
and where do rendered KPI cards originate, before this fix.

## Step 1 — where the Picker got its data (before this fix)

`GET /api/dashboard/{dashboard_id}/picker` (added in the prior Smart KPI & Chart Picker sprint)
had exactly ONE source, gated on which dashboard type it was:

```python
if dashboard_id in _SEM_DASHBOARDS:      # in-memory-only, per-process cache
    return _picker_options_semantic(dashboard_id)   # re-fetches bundle.model.all_measures()
...
dataset = await db.get(Dataset, uuid.UUID(str(dataset_id)))   # CSV Dataset-table row
...
return _picker_options_from_metadata(metadata)                 # re-runs run_semantic_parse
```

Both branches **independently re-discovered** the KPI list from the dataset — neither ever
looked at the dashboard's own already-rendered `schema["widgets"]`. `_SEM_DASHBOARDS` is
populated only inside `studio_session/orchestrator.py::_generate` at generation time
(`register_semantic_dashboard`), and it is **process-memory only** — it is never persisted to
disk and is empty again after every backend restart, or for any dashboard whose generating
process is not the one currently serving requests.

## Step 2 — where rendered KPI cards actually come from

The Dashboard viewer never calls anything resolution-dependent. `GET /api/dashboard/{id}` reads
`_REGISTRY[dashboard_id]`, a dict **loaded from disk** (`data/dashboards/*.json`) at backend
startup and kept current by `_save_dashboard` on every write. The KPI cards inside that schema
were built once, at generation time, by `query_dashboard/builder.py::_kpi_widget` — which itself
reads from the Canonical Analysis chain (Figure Registry values via `QuerySpec`, Semantic
Registry classification via `classify_semantic_type`/`render_rule_for`/`render_display_value`,
Decision Package headline via `canonical.metric`) — exactly the "expected sources" this mission's
Step 2 names. The resulting widget dict is stamped with `type: "kpi"`, `metric`, `title`,
`format`, `semanticType`, `unit`, `validationState` and persisted as part of the schema.

## Step 3 — the divergence, confirmed live

Reproduced against `sem-crm-2a13d0-medium`, a real, persisted, semantic dashboard that renders
one KPI card ("Customer Lifetime Value") and had never been regenerated inside the currently
running backend process (so `_SEM_DASHBOARDS` had no entry for it):

```
GET /api/dashboard/sem-crm-2a13d0-medium           → 200, KPI widget "Customer Lifetime Value" present
GET /api/dashboard/sem-crm-2a13d0-medium/picker     → 400 "Dashboard has an invalid datasetId."
```

The dashboard renders fine (reads straight from `_REGISTRY`'s persisted schema). The picker
fails outright, because its ONLY source (`_SEM_DASHBOARDS` miss → fall through to the CSV
`Dataset`-table path → `uuid.UUID("sqlite:/tmp/pytest-of-root/.../crm.db")` raises `ValueError`)
had nothing to give it. The frontend's `AddWidgetControl` catches ANY picker-fetch error and
silently renders `{kpis: [], kpiCount: 0}` — which is exactly "0 KPIs Available / No KPIs
discovered," matching the mission's reported symptom exactly.

**This is duplicate discovery, confirmed** (Step 3's question): the Picker ran its own,
independent, fragile "Dataset → Picker" path instead of consuming what "Dataset → Dashboard"
had already computed and persisted. See [INTEGRATION_REPORT.md](INTEGRATION_REPORT.md) for the
fix and [CANONICAL_KPI_REGISTRY.md](CANONICAL_KPI_REGISTRY.md) for the new, single source of
truth.
