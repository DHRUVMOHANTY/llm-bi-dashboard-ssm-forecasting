# Analytics Quality Sprint 1 — Metric Semantic Integrity

## Objective, restated

Increase trust in the Executive Analytics Platform by ensuring every KPI is interpreted,
formatted, validated, and rendered according to its semantic meaning — semantic correctness
only, no change to ranking, forecasting, executive reasoning, dashboards (structure), or
recommendations.

## What was built

`services/backend/semantic_registry/` (new package) — see `SEMANTIC_REGISTRY.md` for the full
design, `UNIT_CLASSIFICATION.md` for classification priority, `SEMANTIC_VALIDATION_RULES.md`
for the range/warning rules, `SEMANTIC_INTEGRITY_BENCHMARK.md` for live cross-domain numbers.

Six new files (`models.py`, `classifier.py`, `rendering.py`, `validation.py`, `integrity.py`,
`registry.py`, `audit.py`, `__init__.py` — 8 counting `__init__`), one new test file
(`tests/test_semantic_registry.py`, 21 tests).

## The bug found and fixed

`query_dashboard/builder.py` scaled percent-format KPI values on the WRONG condition
(`if fmt == "percent": value *= 100.0`, when `"percent"` from `semantic_parser.
measure_detector` specifically means "already 0-100, don't scale"). This is the exact,
traceable cause of the brief's three headline examples (Attrition Rate = 1154%, Retention
Rate = 8869%, Absenteeism = 447% — each is the real percentage × 100 a second time). Fixed at
both call sites (the executive-summary headline value, and `_kpi_widget`, used by both the
main KPI-overview row and every section-level KPI widget) by routing the value through the new
registry's `classify_semantic_type()` → `render_rule_for()` → `render_display_value()` chain,
which distinguishes Percentage (no scaling) from Ratio (scale ×100) correctly.

**A second, independent instance of the same bug class was found and fixed during this
sprint's own validation** (not in the original brief): `semantic_model/derived_metrics.py`
hardcodes `format_hint="percent"` on synthesized ratio measures (Margin % = Profit / Revenue)
even though the computed value is always a raw 0-1-ish fraction. The registry's first draft,
which trusted the bare `format_hint` string, would have "fixed" Attrition/Retention/
Absenteeism while silently introducing the OPPOSITE bug on Margin % (13% → "0.13%") —
caught live by inspecting the audit script's real output before writing this report, not
theorized. Fixed by preferring `metric_intelligence`'s `MetricRole.RATIO` signal (a
construction-time fact: this measure is always a computed quotient) over the format_hint
string. Documented in full in `SEMANTIC_INTEGRITY_BENCHMARK.md`'s before/after table — this
sprint's own "stop and report anything that looks like a regression before shipping"
discipline, applied to a bug in this sprint's OWN new code, exactly as every prior mission in
this project has done for its own new tooling.

## Files touched — the complete accounting

**New, additive only:**
- `services/backend/semantic_registry/` (8 files)
- `services/backend/tests/test_semantic_registry.py`
- `services/frontend/dashboard_v2/widgets/KPIWidget.tsx` — additive `SemanticWarningBadge`
  (new function), wired into all 3 existing render variants via the already-existing
  `headerRight` prop slot (`WidgetWrapper`) and a new `<span>` beside the title in `lead`/
  `strip` — no existing markup removed or restructured.
- `services/frontend/shared/schema_types/dashboard.ts` — 4 new optional fields on
  `KpiWidgetSchema` (`semanticType`, `unit`, `validationState`, `semanticWarning`); every
  existing field untouched.

**Edited, surgically:**
- `services/backend/query_dashboard/builder.py` — the headline-value block (~10 line diff)
  and `_kpi_widget()` (the scaling logic replaced; 2 new optional kwargs `ranking=None,
  adapter=None` added to its signature, both defaulted so every pre-existing call site that
  doesn't pass them is unaffected; 4 new keys added to its returned dict). The
  `_build_kpi` closure's call site (KPI-overview row) now passes `ranking`/`adapter` (both
  already in scope in `build_query_dashboard`); the `_render_section` call site
  (section-level KPI widgets) is unchanged — it gets the core fix via format-hint-only
  classification, without EKL enrichment (that function doesn't have `adapter` in scope, and
  threading it through was judged a larger, unnecessary diff for this sprint's scope).

**Not touched, anywhere:** `executive_metric_intelligence/`, `metric_intelligence/` (read
from, never written to), `evidence_coverage/`, `decision_intelligence/`, `driver_engine/`,
`recommendation_engine/`, `risk_engine/`, `dashboard_intelligence/` (Widget Planner),
`analysis_planner/` (KPI Planner), `qa_engine/`, `analytics_evaluation/`, `business_
plausibility/` (read from via `constraints.py`'s public functions, never written to),
`schema_assembler/`, `query_presentation/`, `narrative_graph/`, `studio_session/
orchestrator.py`.

## Validation — live, not projected

- **New tests**: 21/21 passing (`tests/test_semantic_registry.py`).
- **Existing dashboard tests**: `tests/test_query_dashboard.py` — 27/27 passing, including the
  pre-existing `assert margin["format"] == "percent"` assertion (still true — Ratio's legacy
  format is `"percent"` too, just correctly scaled first).
- **Full backend pytest suite**: run twice (before and after the Margin % classifier fix) —
  same 4 pre-existing Northwind/asyncio baseline failures every mission this project reports,
  **0 new failures** both times.
- **Cross-domain semantic benchmark**: `python -m semantic_registry.audit` across all 14
  `CANONICAL_DOMAINS` (superset of the mission's required 8: HR, Finance, Marketing,
  Manufacturing, Retail, Logistics, CRM — Sales is represented by `northwind`/`chinook`/
  `superstore`, this project's standard sales-domain fixtures) — **0 impossible percentages, 0
  incorrect units, 0 formatting errors**, 50 KPI widgets scanned, 0 domains errored. Full
  numbers: `SEMANTIC_INTEGRITY_BENCHMARK.md`.
- **Analytics-decision regression**: `python -m ci.run_gates` (Phase A's own regression gate,
  unmodified) against `ci/baseline_benchmark.json` — decisionLayerCoherencePct,
  evidenceOwnershipPct, qaVerdictPassRatePct, qaTraceabilityPassRatePct, businessPlausibilityAvg,
  moneyBiasPct, executiveReadinessPct all matched the existing baseline exactly. **All gates
  passed.** See `GO_NO_GO.md` for the literal run output.

## Success criteria — checked against the brief

| Criterion | Status |
|---|---|
| Every metric has exactly one semantic type | Met — `classify_semantic_type` always returns exactly one `SemanticType`, defaulting to Unknown rather than guessing |
| Impossible KPI values are detected | Met — `check_range`, live-verified via the reconstructed-8869%-input test |
| Units are correct | Met for the 39/50 audited metrics this sprint classifies (query_dashboard's own KPI widgets); the remaining 11 belong to a separate, forbidden-to-touch code path (`narrative_graph`) — disclosed, not silently left |
| Formatting matches semantic type | Met — `render_rule_for` is the single source of truth for every type's format |
| Dashboard trust improves | The exact reported symptom (1154%/8869%/447%) no longer occurs; live-verified across all 14 domains |
| No ranking changes | Confirmed — `ci/run_gates.py` decisionLayerCoherencePct/evidenceOwnershipPct unchanged |
| No forecasting changes | Confirmed — no file under any forecast-producing module was touched |
| No executive reasoning changes | Confirmed — qaVerdictPassRatePct/businessPlausibilityAvg/moneyBiasPct/executiveReadinessPct all matched baseline |

See `GO_NO_GO.md` for the final recommendation.
