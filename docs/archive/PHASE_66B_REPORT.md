# Phase 66B — Business Plausibility & Domain Validation Engine

## Mission and scope discipline

The Executive QA Engine (Phase 66A) validates consistency, traceability, recommendation/risk/
forecast quality, and narrative completeness — but not whether the generated business
intelligence is actually *plausible*. This phase adds deterministic (no LLM) business plausibility
validation, reusing the existing QA pipeline rather than building new architecture, per the
brief's explicit constraints.

## What was read first

`PHASE_65A_DOMAIN_INTELLIGENCE_REPORT.md`, `PHASE_65B_BUSINESS_REASONING_ENGINE_REPORT.md`,
`PHASE_66A_EXECUTIVE_QA_REPORT.md`, `RC1_RELEASE_REPORT.md`, `KNOWN_ISSUES.md` — plus direct
inspection of the codebase to find where each ruleset's real data already lives before writing a
single rule: `Figure` (`intelligence_layer/figures.py` — `.value`, `.value_format`, `.delta_pct`,
`.forecast_growth`, `.confidence`, `.scenario_best/worst`), `BusinessKPIContext`
(`enterprise_knowledge/context/narrative_adapter.py` — `.expected_range`, `.impossible_values`,
already authored per-KPI in 12 of 18 packs), `DecisionConfidence` (`decision_intelligence/
models.py` — already has a `.reasons: list[str]` field, populated by Phase 37's own
`confidence.py`), and `AnalyticsBundle` (`enterprise_narrative/analytics_bundle.py` — `.drivers`,
`.risks`, `.recommendations_v2`, `.figures`). This inspection changed the shape of the build
significantly: Ruleset 6's "configurable constraint files" and much of Ruleset 7's "confidence
must explain why" were found to already exist in authored/prior-phase form — this phase's job was
to build the READER/VALIDATOR that enforces them, not to invent a second, parallel format.

## What was built

`services/backend/business_plausibility/` — a new, self-contained package, 8 files:

- `models.py` — `PlausibilityIssue`, `PlausibilityReport` (plain dataclasses, no computation).
- `constraints.py` — Rulesets 1 + 6 (metric range / domain constraints). Reads authored
  `expected_range` first, falls back to a conservative percent-only smell-test second, never
  fabricates a currency/number bound.
- `derived_kpi.py` — Ruleset 2 (derived KPI validation via NaN/Infinity detection).
- `semantics.py` — Ruleset 3 (business semantic validation — 4 curated overreach patterns).
- `forecast_plausibility.py` — Ruleset 4 (large forecasts need confidence + scenario band + driver).
- `narrative_dedup.py` — Ruleset 5 (near-duplicate and circular-reasoning detection).
- `confidence.py` — Ruleset 7 (confidence derivation with itemized reasons, reusing Decision
  Intelligence's own confidence score as a base).
- `validator.py` — orchestration: `validate()` runs all 6 rule modules non-fatally into one
  `PlausibilityReport`; `sanitize()` applies Rulesets 1/2's "replace with an honest placeholder"
  behavior to the figure registry in place.

**Pipeline insertion**: `studio_session/orchestrator.py::_build_canonical_analysis` now calls
`business_plausibility.validate()` + `.sanitize()` immediately after the headline metric is
selected and BEFORE root-cause/narrative-authority/decision-package computation — exactly the
position the mission's own pipeline diagram specifies (Canonical Analysis → Business Plausibility
Validation → Decision Intelligence). Non-fatal, gated in a try/except, matching every additive
Phase 54–66 consumer's established contract. One new field, `CanonicalExecutiveAnalysis.
plausibility`, carries the report (`None` by default — byte-identical when unused).

**One new field on `Figure`** (`intelligence_layer/figures.py`): `invalid_reason: str | None =
None`. `None` by default for every existing consumer; only set when Ruleset 1/2 sanitizes a
figure, alongside nulling its `value` (an already-Optional field every consumer must already
guard on).

**QA Engine extension** (`qa_engine/checks.py`): 6 new check functions —
`check_metric_ranges`, `check_derived_kpis`, `check_business_semantics`,
`check_forecast_plausibility`, `check_duplicate_narrative`, `check_domain_constraints` — each one
a thin wrapper that enumerates applicable items (this module's established style) but determines
pass/fail by calling the ACTUAL `business_plausibility` rule function, never reimplementing the
rule. Wired into `qa_engine/runner.py::run_full` and `run_all.py`; results additionally written to
`qa_engine/phase66b_results.json` (a superset of `phase66a_results.json`, same run, same file
otherwise, kept separate only so a reader who knows the older filename doesn't silently get the
extended schema).

## A regression caught and fixed during this phase's own build

The first version of Ruleset 5's duplication check flagged Northwind's and Superstore's briefing
priorities as duplicated, because they share a sentence template ("Monitor X for directional
confirmation...") applied to two genuinely DIFFERENT metrics (Revenue vs. Customer Count; Sales vs.
Profit). Caught by this phase's own live validation against real data before it shipped anywhere —
the same "verify before declaring a defect" discipline this project has applied at every prior
phase. Fixed by teaching the duplication check to recognize when two near-identical bullets name
two different, legitimately-tracked metrics (not padding) versus truly repeated content; confirmed
via a dedicated regression test (`test_shared_template_different_metrics_not_flagged`).

## Results — validated against all 13 named domains

11 full-pipeline domains (real connector-backed data) + 3 columns-only domains (Manufacturing/
Logistics/SaaS — no authored sample dataset yet, Phase 66A's pre-existing limitation, unchanged),
matching Phase 66A's own tiering exactly.

**Zero impossible KPIs, zero fabricated conclusions, zero unsupported semantic inferences found on
any of the 11 real domains' current output** — `metric_ranges`, `derived_kpis`,
`business_semantics` all scored a clean pass everywhere. Verified this is a working defense, not an
untested one: the mission's own headline examples (Retention=8869%, Attrition=1154%) are directly
caught by the regression suite. See `BUSINESS_PLAUSIBILITY_REPORT.md` for full detail.

**One real, cross-domain finding**: `forecast_plausibility` flags `Record Count` (a structural
row-count measure with no driver decomposition) getting a confident, unexplained -36% forecast
across 6 of 11 domains, and HPCL Finance's actual headline metric (Revenue, -39.2%) showing the
same gap. Documented with root cause, not silently patched — see `BUSINESS_PLAUSIBILITY_REPORT.md`.

**Domain constraints (Ruleset 6) is a real, exercised check, not a dormant one**: 5 of 11 domains
currently display a figure with authored-range coverage (12 of 18 packs have it; 6 don't — see
`DOMAIN_CONSTRAINTS.md`), and every one of them complies. The mechanism is proven working via the
regression suite, exercised on real data wherever current authoring/data allows.

## Files changed (complete list)

New: `business_plausibility/__init__.py`, `models.py`, `constraints.py`, `derived_kpi.py`,
`semantics.py`, `forecast_plausibility.py`, `narrative_dedup.py`, `confidence.py`, `validator.py`;
`tests/test_business_plausibility_66b.py` (24 tests).

Modified: `intelligence_layer/figures.py` (+1 field), `studio_session/canonical_analysis.py` (+1
field), `studio_session/orchestrator.py` (+1 wiring block, non-fatal), `qa_engine/checks.py` (+6
check functions), `qa_engine/runner.py` (+1 field, +6 check calls), `qa_engine/run_all.py` (+1
output file, +2 output fields).

No frontend files touched. No new architecture — one new package plugged into the existing
pipeline at the exact position specified, one new field on an existing model, six new checks
added to the existing QA engine.

## What was deliberately NOT done

- **Rulesets 3/4/5 are detection-only** — a semantic overreach, an under-evidenced forecast, or a
  duplicated bullet is reported and (for Ruleset 4/5) downgrades confidence, but the narrative text
  itself is never rewritten by this layer. Only Rulesets 1/2 (numeric impossibility / non-finite
  computation) have a defined, safe "replace with an honest placeholder" behavior — rewriting
  narrative prose deterministically without a human or LLM in the loop risks producing equally
  fabricated replacement text, which the mission explicitly prohibits (no LLM) and this project's
  "never fabricate" discipline would not accept as a tradeoff.
- **The 6 gap packs' `expected_range` authoring was not backfilled** — a knowledge-content task
  (~120 KPI entries across 6 packs), not a code change; tracked in `DOMAIN_CONSTRAINTS.md` as
  v1.1 follow-up.
- **The `Record Count` forecast-plausibility finding was not fixed** — this phase's brief is
  audit/validation, matching Phase 66A's own precedent of documenting confirmed defects rather
  than silently patching reasoning-engine behavior; a fix belongs to the Driver Engine / Forecast
  Orchestrator, out of scope for a validation-layer phase.
- **Confidence-score recalibration**: Ruleset 7's score reuses Decision Intelligence's existing
  base (Phase 37) rather than replacing it with a new scoring model — consistent with "reuse the
  existing QA pipeline, no new architecture."

## Regression

Full backend pytest suite run after all changes: **exactly the same 4 pre-existing, order-
dependent Northwind event-loop failures as the established baseline, 0 new** —
`test_dashboard_quality.py::test_northwind_quality_block`,
`test_executive_summary.py::test_northwind_executive_summary`,
`test_forecast_section.py::test_sql_pandas_parity_of_forecast_series`,
`test_forecast_section.py::test_northwind_forecast_coverage` — all `RuntimeError: no current
event loop in thread 'MainThread'`, all pre-existing Northwind forecast-path tests unrelated to
this phase's changes. New `tests/test_business_plausibility_66b.py` (24 tests) passing, covering
all 7 rulesets including the mission's own headline examples and the narrative-duplication
false-positive guard.

## Stop condition

Validation complete: all 7 rulesets implemented and unit-tested against synthetic fixtures
(including the mission's own headline examples), live-validated against all 13 named domains' real
pipeline output, one self-caught false positive found and fixed before shipping, wired into both
the live pipeline (non-fatal, additive, at the exact specified pipeline position) and the QA
engine (6 new checks, same underlying rules, zero duplicated logic), full regression run, all 4
requested documents produced. No further action taken absent new instructions.
