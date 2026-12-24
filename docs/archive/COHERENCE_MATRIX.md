# Coherence Matrix

Every cell compares a rendered surface's own metric anchoring against `ca.metric` (the canonical,
evidence-aware headline pick — the ground truth an executive reading the headline would assume
every other card is "about"). Captured from REAL, freshly-generated dashboards for all 14 canonical
domains (single-surface), cross-verified against a full-package (dashboard+memo+presentation)
generation for 2 domains (Manufacturing, Retail) — both showed memo/presentation byte-identical to
the dashboard on every column below, confirming the pattern generalizes across surfaces without
needing all 14×3 combinations regenerated.

`N/A` = the surface genuinely rendered nothing for this row (no chart widget, no forecast widget) —
a distinct, separate finding from a mismatch (see `ROOT_CAUSE_ANALYSIS.md`'s "renderer limitation"
category), not scored as incoherent.

| Domain | ca.metric | Headline Text | KPI Tiles | Primary Chart (yAxis) | Forecast Section | decisionLayer (drivers/risks/recs/outlook) |
|---|---|---|---|---|---|---|
| retail | Revenue | MATCH | MATCH | MATCH | MATCH | MATCH |
| marketing | Ad Spend | MATCH | MATCH | MATCH | MATCH | MATCH |
| pipeline | Maintenance Cost | MATCH | MATCH | MATCH | MATCH | MATCH |
| lpg | Dispatch Volume | MATCH | MATCH | N/A | N/A | **MISMATCH** (Record Count) |
| supply_chain | Carrying Cost | MATCH | MATCH | MATCH | MATCH | MATCH |
| crm | Customer Lifetime Value | MATCH | **MISMATCH** | N/A | N/A | **MISMATCH** (Record Count) |
| finance | Revenue Growth | MATCH | MATCH | **MISMATCH** (Revenue) | **MISMATCH** (Revenue) | **MISMATCH** (Revenue, via forecastOutlook — drivers/risks/recs empty) |
| hr | Payroll Cost | MATCH | MATCH | MATCH | MATCH | N/A (nothing rendered) |
| northwind | Revenue | MATCH* | MATCH | MATCH | MATCH | MATCH |
| chinook | Customer Count | MATCH | MATCH | N/A | MATCH | MATCH |
| superstore | Sales | MATCH | MATCH | MATCH | N/A | MATCH (partial: only a risk card rendered) |
| manufacturing | Wip Inventory Turns | MATCH | **MISMATCH** | N/A | N/A | **MISMATCH** (Record Count) |
| logistics | Freight Spend | MATCH | MATCH | MATCH | MATCH | MATCH |
| saas | Mrr | MATCH | MATCH | MATCH | MATCH | MATCH |

\* Northwind's headline is the multi-metric "mixed picture" archetype phrasing ("A Mixed Picture
Across customers and products"), not a single-metric template — correctly reflects an archetype
where no one metric dominates; not a defect.

## Coherence percentages

| Propagation edge | MATCH | MISMATCH | N/A | Coherence (MATCH / evaluable) |
|---|---|---|---|---|
| Headline Text | 14 | 0 | 0 | **100.0%** |
| KPI Tiles | 12 | 2 | 0 | **85.7%** |
| Primary Chart | 9 | 1 | 4 | **90.0%** (of 10 evaluable) |
| Forecast Section | 9 | 1 | 4 | **90.0%** (of 10 evaluable) |
| decisionLayer | 9 | 4 | 1 | **69.2%** (of 13 evaluable) |
| **Overall (4 substantive edges, excl. headline)** | 39 | 8 | 9 | **83.0%** (39/47 evaluable) |

**4 of 14 domains (28.6%) — LPG, CRM, Finance, Manufacturing — have at least one incoherent
surface.** These are exactly the 4 domains where `ca.metric ≠ registry.lead_forecast_metric`; every
single MISMATCH cell in this matrix, with no exception, traces back to that one divergence. The
KPI-tile mismatches (CRM, Manufacturing) are not a 5th and 6th affected domain — they're the same 2
of the 4 where `plan_kpis`' own, entirely separate role-based filter also happens to exclude the
correct metric (see `ROOT_CAUSE_ANALYSIS.md`).

**10 of 14 domains (71.4%) are fully coherent** across every evaluable surface — the common case,
where every independent selection mechanism happens to agree because they're all drawing on
similar underlying tier/importance signals.
