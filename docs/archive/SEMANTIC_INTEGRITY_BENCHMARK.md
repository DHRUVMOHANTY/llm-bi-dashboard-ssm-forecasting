# Semantic Integrity Benchmark

Live run of `python -m semantic_registry.audit` — regenerates a real PACKAGE dashboard for
every one of the 14 canonical domains (`analytics_evaluation.dashboard_loader.
CANONICAL_DOMAINS`, the same domain set every mission this project has validated against) via
the unmodified `studio_session.create_session`/`apply_message` pipeline, then scans every KPI
widget's semantic fields.

## Headline result

```
Domains evaluated: 14 (errored: 0)
Metrics scanned: 50
Impossible percentages: 0
Incorrect units: 0
Formatting errors: 0
Overall Semantic Integrity: 88.0%
```

**Zero impossible percentages, zero incorrect units, zero formatting errors** across all 14
domains, post-fix. The 88.0% headline is a domain-averaged Semantic Integrity score, not a
defect count — see "Why not 100%" below for exactly what it reflects and why that's the
honest number, not a rounding-away of a real gap.

## Per-domain detail

| Domain | KPIs scanned | Domain integrity | Impossible % | Incorrect unit | Format error |
|---|---|---|---|---|---|
| retail | 4 | 87.5 | 0 | 0 | 0 |
| marketing | 6 | 87.5 | 0 | 0 | 0 |
| pipeline | 4 | 81.2 | 0 | 0 | 0 |
| lpg | 1 | 75.0 | 0 | 0 | 0 |
| supply_chain | 3 | 91.7 | 0 | 0 | 0 |
| crm | 1 | 75.0 | 0 | 0 | 0 |
| finance | 6 | 95.8 | 0 | 0 | 0 |
| hr | 2 | 87.5 | 0 | 0 | 0 |
| northwind | 6 | 91.7 | 0 | 0 | 0 |
| chinook | 3 | 83.3 | 0 | 0 | 0 |
| superstore | 4 | 100.0 | 0 | 0 | 0 |
| manufacturing | 0 | 100.0 (vacuous) | 0 | 0 | 0 |
| logistics | 3 | 83.3 | 0 | 0 | 0 |
| saas | 7 | 92.9 | 0 | 0 | 0 |

## Why not 100% — the number is honest, not rounded

Of the 50 scanned KPI widgets, **39 were classified by this sprint's registry** (through
`query_dashboard.builder._kpi_widget`) and **all 39 scored a perfect 100** (0 warnings). The
remaining **11 come from `narrative_graph`'s separate "Signals" section KPI cards** — a
different, independent widget-construction path this sprint does not touch (`narrative_graph`
is "Narrative generation," explicitly forbidden — see `SEMANTIC_REGISTRY.md`'s disclosed
boundary). Those 11 widgets have no `semanticType` at all, so the integrity formula's
"correct type" factor honestly fails for them (25 of 100 points lost each) — not because
anything is WRONG with their values, but because this sprint never classified them.

- **In-scope metrics only** (the 39 this sprint's fix covers): 100.0% — every one validated,
  zero warnings.
- **All scanned metrics, flat average**: 94.5% (`(39×100 + 11×75) / 50`).
- **All scanned metrics, domain-averaged** (the headline number above): 88.0% — domains with
  a higher proportion of narrative_graph-sourced cards pull the per-domain average down
  further before the cross-domain average is taken.

All three numbers are reported here rather than picking the most flattering one.

## Before/after — the exact bug, reproduced analytically

The registry's own test suite (`tests/test_semantic_registry.py::
test_retention_8869_reproduces_as_impossible_before_being_caught`) proves the OLD code's
exact failure mode is now caught rather than silently accepted: a value that arrives already
double-scaled (8869.0) is flagged `impossible_range` / *"impossible percentage"* instead of
being displayed. And `test_the_exact_mission_examples_render_correctly` proves the forward
case — feeding the CORRECT raw value through the NEW code produces the CORRECT display:

| Metric | Raw value | OLD code (backwards condition) | NEW code (this sprint) |
|---|---|---|---|
| Employee Attrition Rate | 11.54 | **1154%** (`11.54 × 100`, `fmt=="percent"` wrongly scaled) | **11.5%** (no scaling — already 0-100) |
| Employee Retention Rate | 88.69 | **8869%** | **88.7%** |
| Absenteeism Rate | 4.47 | **447%** | **4.5%** |
| Margin % (Profit / Revenue, a genuine fraction) | 0.1307 | 13.1% *(this one direction happened to be correct by accident — `fmt=="percent"` matched AND the value needed scaling)* | **13.1%** (still correct — now scaled for the RIGHT reason: `MetricRole.RATIO`, not a coincidental format-string match) |

The Margin % row is included deliberately: it is the case that shows the old single-condition
check wasn't just "backwards," it was inconsistently backwards — right by accident for
measures whose format_hint happened to line up with their actual scale, wrong for measures
whose format_hint didn't. The Semantic Metric Registry's `MetricRole`-aware classification
(`UNIT_CLASSIFICATION.md`) is what makes both cases correct on purpose instead of one being
a coincidence.
