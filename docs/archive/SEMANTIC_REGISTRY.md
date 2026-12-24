# The Semantic Metric Registry

`services/backend/semantic_registry/` — new, additive package. Interprets, formats, and
validates every KPI according to its actual semantic meaning. Zero files in the mission's
forbidden list (Executive Metric Hierarchy, Ranking, Evidence Coverage, Decision Layer,
Forecast Models, Driver Engine, Recommendation Engine, Risk Engine, Widget Planner, KPI
Planner, Executive QA, Analytics Evaluation, Business Plausibility scoring, Dashboard layout,
Memo, Presentation, Narrative generation) were modified — see `SPRINT1_REPORT.md` for the
complete file-by-file accounting.

## The bug this sprint traces to its exact source

The brief's three headline symptoms — Attrition Rate = 1154%, Retention Rate = 8869%,
Absenteeism = 447% — are each a real percentage multiplied by 100 a second time
(11.54% → 1154%, 88.69% → 8869%, 4.47% → 447%). The root cause, found by direct inspection
of `query_dashboard/builder.py`:

```python
# OLD (both the executive-summary headline and every KPI card):
if fmt == "percent":
    value *= 100.0
```

`semantic_parser/measure_detector.py::_format_hint()` assigns `FormatHint.PERCENT` (as opposed
to `FormatHint.RATIO`) specifically once a column's raw values already exceed 1.0 — i.e.
**`"percent"` already means "no scaling needed."** `RATIO` is the case that needs `× 100`
(a genuine 0-1 fraction). The condition above scales the wrong one — it was backwards from
the day `_format_hint` introduced the two-way split. `FormatHint.RATIO` values, meanwhile, were
never scaled at all and displayed as a bare unscaled fraction (0.6, not "60%") — the mirror-image
under-conversion bug.

A second, independent instance of the same *class* of bug was found live while validating this
fix: `semantic_model/derived_metrics.py` hardcodes `format_hint="percent"` on every synthesized
ratio measure (`Margin % = Profit / Revenue`) regardless of the fact that the computed value is
always a raw 0-1-ish fraction by construction — the SAME string means two different things
depending on which layer attached it. Trusting the bare string alone (my registry's first draft)
would have "fixed" Attrition/Retention while silently breaking Margin % (13% → "0.13%"). The
registry's classifier resolves this by preferring `metric_intelligence`'s `MetricRole.RATIO`
(a stronger, construction-time signal — "a derived ratio... recomposed") over the format_hint
string whenever both are available. See `UNIT_CLASSIFICATION.md` for the full priority order.

## Two independent formatting pipelines — and why only one is fixed here

The platform already has a value-RANGE validator, `business_plausibility.constraints.
check_metric_ranges` (Phase 66B Ruleset 1), which nulls out impossible values on
`bundle.figures` (the `FigureRegistry` — feeds insights/narrative/driver/risk/recommendation
text). That module's OWN docstring names "Retention=8869%, Attrition=1154%" as its target
examples — yet the bug still reached dashboards, because **the dashboard KPI card computes its
own value independently**: `query_dashboard.builder._kpi_widget` runs its own query and applies
its own scaling, never touching `bundle.figures`. Fixing the scaling bug required a change at
THAT call site — `business_plausibility` itself needed no change and was not touched.

## What the registry does NOT do

- It computes no new value. Every number it displays is the exact figure the existing query
  already returned — the registry only decides how many places to scale it and what to call it.
- It never selects which measure becomes a KPI, headline, or forecast target (Widget/KPI
  Planner, Executive Metric Hierarchy, Ranking — all untouched).
- It never changes a forecast, a driver, a risk, or a recommendation.
- It never rewrites dashboard/memo/presentation structure, section order, or narrative text.

## Package layout

| File | Step | Responsibility |
|---|---|---|
| `models.py` | — | Plain dataclasses: `SemanticType`, `SemanticClassification`, `RenderRule`, `ValidationRange`, `SemanticWarning`, `RenderedMetric`, `IntegrityBreakdown`, `SemanticMetricEntry`, `SemanticRegistry` |
| `classifier.py` | 1/2 | `classify_semantic_type()` — one type per metric, EKL first |
| `rendering.py` | 3 | `render_rule_for()`/`render_display_value()` — the scale-factor fix lives here |
| `validation.py` | 4/5 | `expected_range_for()`, `validate()` — impossible-range / incorrect-unit / format-mismatch warnings |
| `integrity.py` | 7 | `semantic_integrity_score()`, `aggregate_integrity()` |
| `registry.py` | 1/6 | `build_semantic_registry()`, `render_metric()` — ties everything together |
| `audit.py` | — | Standalone cross-domain benchmark script (not wired into `qa_engine`/`analytics_evaluation` — both forbidden to modify) |

## Where it's wired in

`query_dashboard/builder.py` — the ONE place a dashboard KPI's raw query value becomes a
displayed number:

1. The executive-summary headline value (`build_executive_briefing`'s input).
2. `_kpi_widget()` — every KPI card in the `kpi_overview` section AND every section-level KPI
   widget (`_render_section`'s own call site).

Both call sites build a `SemanticClassification` from whatever of `ranking`/`adapter` is
already in scope (full EKL-aware classification for the primary KPI row; format-hint-only
classification for section KPIs, which don't have `adapter` threaded to them — still gets the
core scale fix, just without authored enrichment) and stamp four new, additive fields onto the
existing widget dict: `semanticType`, `unit`, `validationState`, `semanticWarning`. No existing
key was renamed, removed, or repurposed.

## Known, disclosed boundary: `narrative_graph`'s own KPI cards

`narrative_graph/render_dashboard.py` builds its own, independent `"type": "kpi"` widgets for
the "Signals" section of a PACKAGE-built dashboard, from `NarrativeGraph` facts — a completely
separate code path from `query_dashboard.builder._kpi_widget`. `narrative_graph` is explicitly
"Narrative generation," on this mission's forbidden-to-modify list, so these widgets are
**not** classified by this sprint (confirmed live: 11 of 50 audited KPI widgets across the 14
canonical domains have no `semanticType`, all from this source). They use `f.unit` rather than
the buggy `fmt == "percent"` pattern this sprint fixed, so they are not known to share the
symptom — but they were not audited, and fixing them (if a future audit finds they do) is a
separate mission, since it requires touching a forbidden file.
