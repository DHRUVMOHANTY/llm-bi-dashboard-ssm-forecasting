# Evidence Coverage Report

Coverage measured before and after the Evidence Coverage Sprint's Step 4 changes (the new,
additive `evidence_coverage/` module — see `EVIDENCE_ROOT_CAUSE.md` for why coverage was sparse
and the architecture used to fix it without touching ranking or rendering). All numbers below are
from live regeneration of all 14 canonical domains, captured before and after the code change,
same container, same data.

## Overall (179 candidates across 14 domains)

| Evidence type | Before | After | Change |
|---|---|---|---|
| Forecast coverage | 25/179 (14.0%) | 166/179 (92.7%) | **+78.7 pts** |
| Risk coverage | 9/179 (5.0%) | 50/179 (27.9%) | **+22.9 pts** |
| Driver coverage | 9/179 (5.0%) | 39/179 (21.8%) | **+16.8 pts** |
| Recommendation coverage | 12/179 (6.7%) | 42/179 (23.5%) | **+16.8 pts** |
| Business Objective resolution | 0/179 (0.0%) | 0/179 (0.0%) | unchanged — see `EVIDENCE_ROOT_CAUSE.md` Step 5 |

All 4 in-scope success targets ("increase substantially") met. Objective resolution deliberately
untouched — see below.

## Per-domain

| Domain | Candidates | Forecast before→after | Risk before→after | Driver before→after | Rec before→after |
|---|---|---|---|---|---|
| Retail | 12 | 2→12 (16.7%→100%) | 1→4 (8.3%→33.3%) | 1→4 (8.3%→33.3%) | 1→4 (8.3%→33.3%) |
| Marketing | 11 | 2→11 (18.2%→100%) | 1→6 (9.1%→54.5%) | 1→6 (9.1%→54.5%) | 1→6 (9.1%→54.5%) |
| Pipeline | 12 | 2→12 (16.7%→100%) | 1→3 (8.3%→25.0%) | 1→3 (8.3%→25.0%) | 1→3 (8.3%→25.0%) |
| LPG | 11 | 1→11 (9.1%→100%) | 1→1 (9.1%→9.1%) | 1→2 (9.1%→18.2%) | 1→1 (9.1%→9.1%) |
| Supply Chain | 12 | 2→12 (16.7%→100%) | 0→3 (0%→25.0%) | 1→5 (8.3%→41.7%) | 1→4 (8.3%→33.3%) |
| CRM | 12 | 1→12 (8.3%→100%) | 1→2 (8.3%→16.7%) | 1→2 (8.3%→16.7%) | 1→2 (8.3%→16.7%) |
| Finance | 10 | 2→10 (20.0%→100%) | 0→2 (0%→20.0%) | 0→2 (0%→20.0%) | 1→3 (10.0%→30.0%) |
| HR | 12 | 2→12 (16.7%→100%) | 1→2 (8.3%→16.7%) | 1→2 (8.3%→16.7%) | 1→2 (8.3%→16.7%) |
| Northwind | 15 | 4→10 (26.7%→66.7%) | 0→6 (0%→40.0%) | 0→0 (0%→0%) | 0→1 (0%→6.7%) |
| Chinook | 5 | 2→4 (40.0%→80.0%) | 0→1 (0%→20.0%) | 0→0 (0%→0%) | 1→2 (20.0%→40.0%) |
| Superstore | 7 | 0→0 (0%→0%) | 1→7 (14.3%→100%) | 0→0 (0%→0%) | 0→0 (0%→0%) |
| Manufacturing | 21 | 1→21 (4.8%→100%) | 1→2 (4.8%→9.5%) | 1→2 (4.8%→9.5%) | 1→2 (4.8%→9.5%) |
| Logistics | 19 | 2→19 (10.5%→100%) | 0→2 (0%→10.5%) | 0→2 (0%→10.5%) | 1→3 (5.3%→15.8%) |
| SaaS | 20 | 2→20 (10.0%→100%) | 1→9 (5.0%→45.0%) | 1→9 (5.0%→45.0%) | 1→9 (5.0%→45.0%) |

Forecast coverage reaches 100% on 11 of 14 domains — the 3 exceptions each have a concrete,
documented reason (not a gap in this sprint's work): Northwind and Chinook have a handful of
non-time-series-able candidates (identifiers, near-constant reference columns); Superstore's
entire dataset produces "no series produced" for every candidate, including its own headline — a
pre-existing connector/data limitation unrelated to this sprint's changes (see
`FORECAST_COVERAGE_REPORT.md`).

Driver/Risk/Recommendation coverage trails Forecast coverage everywhere, because they depend on
the SAME materiality and dimension-consistency gates the engines already enforced for the single
headline metric — a candidate with a forecast can still legitimately produce zero drivers/risks/
recommendations if its trend is flat or no dimension decomposes consistently. This is the engines'
existing, correct "no evidence → no output" discipline, now exercised over more candidates, not a
new limitation (see `DRIVER_COVERAGE_REPORT.md` / `RISK_COVERAGE_REPORT.md` for live examples).

## Ranking behaviour — verified unchanged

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

14/14 — the new evidence is computed in a side channel (`evidence_coverage/`) that neither
`metric_intelligence`, `executive_metric_intelligence`, nor any dashboard/memo/presentation
renderer reads. See `EVIDENCE_ROOT_CAUSE.md` for why this was architecturally necessary (the
existing `score_business_importance` DOES read `bundle.figures`/`bundle.risks`, so naively
expanding those shared objects would have changed ranking outcomes in several domains).

Full per-KPI detail: `KPI_EVIDENCE_MATRIX.md`.
