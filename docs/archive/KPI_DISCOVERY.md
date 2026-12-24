# KPI Discovery

Companion to [SMART_PICKER_DESIGN.md](SMART_PICKER_DESIGN.md). Covers mission Steps 1–3.

## Endpoint

`GET /api/dashboard/{dashboard_id}/picker` — read-only, no request body, never mutates the
dashboard or its source. Implemented in `services/backend/api/dashboard.py`.

```json
{
  "kpis": [
    {"name": "Payroll Cost", "semanticType": "currency", "unit": "currency", "aliases": []},
    {"name": "Cost Per Hire", "semanticType": "currency", "unit": "currency", "aliases": []},
    {"name": "Employee Attrition Rate", "semanticType": "percentage", "unit": "percent", "aliases": []},
    {"name": "Employee Engagement Score", "semanticType": "score", "unit": "score", "aliases": []},
    {"name": "Employee Retention Rate", "semanticType": "percentage", "unit": "percent", "aliases": []},
    {"name": "Productivity Index", "semanticType": "index", "unit": "index", "aliases": []},
    {"name": "Record Count", "semanticType": "count", "unit": "count", "aliases": []},
    {"name": "Time To Hire", "semanticType": "duration", "unit": "days", "aliases": []}
  ],
  "hasTimeDimension": true,
  "hasCategoricalDimension": true,
  "kpiCount": 12
}
```

Live-captured against the HR canonical dataset (`/app/data/hr_data.csv`, via
`GET /api/dashboard/sem-hr-f18792-medium/picker`) — the full 12-KPI response matches the mission
brief's own example list almost verbatim (Payroll Cost, Employee Count/Record Count, Employee
Attrition Rate, Employee Retention Rate, Cost Per Hire, Performance Rating, Employee Engagement
Score, Absenteeism Rate all present).

## Step 1 — every available KPI, discovered not guessed

Two source paths, mirroring the existing `insert-kpi`/`insert-chart`/`/query` dual-path pattern
exactly (no new discovery mechanism invented):

- **Semantic / connector-backed dashboards** (`_SEM_DASHBOARDS`, e.g. every studio-session-built
  HR/Finance/Marketing/Retail/Manufacturing/CRM/Sales/Logistics dashboard used throughout this
  project): `default_engine.get_bundle(config).model.all_measures()`.
- **CSV-uploaded dashboards** (`Dataset` DB table): `run_semantic_parse(...).measures`.

No ranking, tiering, or "importance" filtering is applied — every measure the dataset exposes is
listed, exactly per Step 1 ("Display every available KPI discovered for the current dataset").

## Step 2 — semantic badges, from the Semantic Registry

Each KPI's `semanticType` comes from `semantic_registry.build_semantic_registry` /
`classify_semantic_type` (Analytics Quality Sprint 1), called read-only — not re-implemented, not
modified. Priority order is exactly Sprint 1's: EKL-authored units → `metric_intelligence` role →
name/alias keyword tables → `unknown`. The frontend renders a badge glyph per type
(`chartCatalog.ts::badgeFor`):

| semanticType | badge |
|---|---|
| currency | ₹ |
| percentage | % |
| ratio | ÷ |
| count | # |
| index | ◉ |
| duration | ⏱ |
| boolean | ⚑ |
| score | ★ |
| forecast_only | 📉 |
| unknown | ? |

## Step 3 — instant filtering + aliases

Filtering is client-side and instant (`SearchableMultiSelect`'s `useMemo` over the already-fetched
list — no network round-trip per keystroke): it matches the KPI name, its semantic-type label, and
any EKL-authored aliases, all lower-cased substring match.

**Aliases**, where available, come from `business_plausibility.constraints.find_authored_kpi` +
`_concept_aliases` (existing Sprint 1/RFC-era functions, reused read-only) — the same
concept-alias table the platform's own KPI-name resolution already trusts elsewhere. In this
environment `EKL_NARRATIVE_ADAPTER` is off by default (project convention — see
[[project_phase54b_narrative_adapter]]), so `aliases` came back `[]` for every KPI in the live
test above; this is the SAME graceful degradation the rest of the platform already exhibits with
the adapter off, not a picker defect. With the adapter enabled and a matching knowledge pack
resolved, a KPI's `aliases` list would be populated and instantly searchable — e.g. searching
"salary" would match "Payroll Cost" the moment "salary" is an authored alias on the resolved
`payroll_cost` concept, exactly as the mission's Step 3 examples describe. This was not
independently re-verified with the adapter forced on (out of scope for a UX-only sprint whose own
strict rules forbid touching EKL/adapter wiring) — flagged as a known, honest limitation of this
environment's current configuration, not of the picker's logic.
