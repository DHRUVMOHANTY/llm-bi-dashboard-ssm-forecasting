# Evidence Before / After

Per Step 6: coverage only, headline QUALITY not evaluated this sprint (that was the prior
Headline Ranking Audit's job, and will be the "future headline optimization sprint"'s). This
report validates two things: coverage increased substantially, and ranking behaviour is
byte-identical.

## Coverage — before vs. after (179 candidates, 14 canonical domains)

| Evidence type | Before | After | Δ (points) | Target | Met? |
|---|---|---|---|---|---|
| Forecast coverage | 14.0% | 92.7% | +78.7 | increase substantially | **Yes** |
| Risk coverage | 5.0% | 27.9% | +22.9 | increase substantially | **Yes** |
| Driver coverage | 5.0% | 21.8% | +16.8 | increase substantially | **Yes** |
| Recommendation coverage | 6.7% | 23.5% | +16.8 | increase substantially | **Yes** |
| Business Objective resolution | 0.0% | 0.0% | 0 | increase if configuration allows | **N/A — genuine config gate, see `OBJECTIVE_COVERAGE_REPORT.md`** |

4 of 5 targets met; the 5th's own success criterion ("if configuration allows") is honestly not
met — the configuration exists and is proven functional (`qa_engine` already uses it) but flipping
it would break this sprint's OTHER, harder success requirement (ranking unchanged), so it was
correctly left alone.

## Ranking behaviour — the hard constraint

| Domain | Headline before | Headline after | Match |
|---|---|---|---|
| Retail | Revenue | Revenue | ✓ |
| Marketing | Ad Spend | Ad Spend | ✓ |
| Pipeline | Maintenance Cost | Maintenance Cost | ✓ |
| LPG | Dispatch Volume | Dispatch Volume | ✓ |
| Supply Chain | Carrying Cost | Carrying Cost | ✓ |
| CRM | Customer Lifetime Value | Customer Lifetime Value | ✓ |
| Finance | Revenue | Revenue | ✓ |
| HR | Payroll Cost | Payroll Cost | ✓ |
| Northwind | Revenue | Revenue | ✓ |
| Chinook | Customer Count | Customer Count | ✓ |
| Superstore | Sales | Sales | ✓ |
| Manufacturing | Machine Availability | Machine Availability | ✓ |
| Logistics | Freight Spend | Freight Spend | ✓ |
| SaaS | Mrr | Mrr | ✓ |

**14/14 — Ranking behaviour UNCHANGED**, verified by direct before/after regeneration, not
assumed from code inspection alone (though the architecture in `EVIDENCE_ROOT_CAUSE.md` makes
clear WHY it couldn't have changed: the new evidence lives in a side channel nothing in
`metric_intelligence`/`executive_metric_intelligence` reads).

## Rendering — spot-verified unchanged

Retail's `ca.forecasts` (the exact dict `query_dashboard/builder.py`'s Forecast & Outlook section
renders from) contains exactly 2 entries after this sprint's change — the same 2 (`Revenue`,
`Record Count`) it had before, not the 12 the new `evidence_coverage` side channel separately
computed. See `FORECAST_COVERAGE_REPORT.md`.

## Regression

Full backend pytest suite: same 4 pre-existing baseline Northwind/asyncio-event-loop failures this
project has reported every prior phase (`test_northwind_quality_block`,
`test_northwind_executive_summary`, `test_sql_pandas_parity_of_forecast_series`,
`test_northwind_forecast_coverage` — all 4 pass individually in isolation, confirming a pytest
execution-order artifact around `asyncio.get_event_loop()`, unrelated to this sprint's changes),
0 new failures.

## What changed in the codebase

- `services/backend/evidence_coverage/` (NEW package: `__init__.py`, `models.py`, `engine.py`) —
  the additive evidence-expansion engine.
- `services/backend/driver_engine/engine.py` — added optional `metric` parameter to
  `build_drivers` (backward-compatible default `None`).
- `services/backend/intelligence_layer/__init__.py` — added `evidence_coverage` field to
  `RequestIntelligence`; `build_semantic_intelligence` now also computes it (non-fatal, additive).
- `services/backend/studio_session/canonical_analysis.py` — added `evidence_coverage` field to
  `CanonicalExecutiveAnalysis`.
- `services/backend/studio_session/orchestrator.py` — one line copying `intel.evidence_coverage`
  onto `ca.evidence_coverage` in `_build_canonical_analysis`.

No file under `metric_intelligence/`, `executive_metric_intelligence/`'s ranking logic,
`query_dashboard/builder.py`'s rendering, `schema_assembler/`, or any other renderer was touched.
