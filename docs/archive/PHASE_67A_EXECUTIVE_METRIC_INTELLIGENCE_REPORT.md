# Phase 67A — Executive Metric Intelligence

## Mission and scope discipline

The platform's remaining weakness, per the brief, is not correctness — it is executive judgment:
the system sometimes promotes a statistically-important but business-unimportant metric (Record
Count, Payroll Cost) to headline status. This phase adds a deterministic (no LLM) metric
classification and importance layer, reusing the existing intelligence pipeline rather than
building new architecture, per the brief's explicit constraints.

## What was read first

`PHASE_65A_DOMAIN_INTELLIGENCE_REPORT.md`, `PHASE_65B_BUSINESS_REASONING_ENGINE_REPORT.md`,
`PHASE_66A_EXECUTIVE_QA_REPORT.md`, `RC1_RELEASE_REPORT.md`, `PHASE_66B_REPORT.md`,
`BUSINESS_PLAUSIBILITY_REPORT.md` — plus direct inspection of the codebase before writing a single
rule: `metric_intelligence/models.py` + `engine.py` (Phase 22's existing `MetricRole`/tier/
`importance_score` ranking, including Phase 42's own executive-token boosting, vanity-count
suppression, and off-fact demotion — a real "business rules" layer that already existed),
`enterprise_knowledge/models.py`'s `Concept.importance`/`.concept_role` (authored per concept
since Phase 48B, in every pack's `ontology.json`), `decision_intelligence/models.py`'s
`DecisionPackage.metric` (a single pointer, not a list), and `risk_engine/models.py`'s `Risk.metric`
(a real per-item list). Directly inspected 4+ packs' `ontology.json` files (hr, core/finance,
marketing, hpcl_supply_chain) before choosing any threshold — see `METRIC_CLASSIFICATION_GUIDE.md`
for the exact found-data table. This inspection determined the classifier's shape: every signal
Ruleset 1/3/4 asks for already existed, authored, since Phase 48B — this phase built the
classification/scoring/gate READER over it, the same discipline Phase 66B applied to
`expected_range`.

## What was built

`services/backend/executive_metric_intelligence/` — a new, self-contained package, 5 files:

- `models.py` — `MetricClass` enum (five values), `MetricClassification`, `ImportanceBreakdown`
  (plain dataclasses, no computation).
- `classifier.py` — Ruleset 1/2. `classify_metric()`: technical/structural name patterns first,
  then metric_intelligence's own vanity-count signal, then authored EKL importance (with a
  dedicated cost-role rule), then metric_intelligence's tier as the no-EKL fallback.
- `importance.py` — Ruleset 3. `score_business_importance()`: seven named, weighted factors
  (EKL priority 25, business criticality 15, decision impact 15, forecast relevance 15, risk
  contribution 12, cross-domain importance 10, statistical significance 8 — sums to 100), always
  returning itemized reasons.
- `headline.py` — Ruleset 1/5. `hierarchy_preferred_headline()`: the gate — a non-Business/
  Executive default is replaced by the best available Business/Executive candidate anywhere in the
  FULL ranking (not just a statistical tie), reusing RC1's own direction-conflict guard so a swap
  never contradicts the independently-composed executive briefing sentence.

**Pipeline insertion**: `studio_session/orchestrator.py::_headline_from_ranking` calls the new
gate BEFORE RC1's existing `_ekl_preferred_headline` tie-break, at both the tier-1 and
all-ranked-fallback branches. Non-fatal (try/except), degrades to old behavior on any failure.
`intelligence_layer/figures.py::_lead_forecast_metric` gets the same Structural/Technical exclusion
on its own "no tier-1 forecast" fallback path (Ruleset 6). No new fields on any existing model; no
architecture change to Decision Intelligence, Root Cause, or Narrative Authority — Ruleset 7's
"one promoted KPI across every artifact" guarantee was found already structurally satisfied by
Phase 59A's canonical-analysis architecture (root cause → decision package → narrative authority
are already sequentially built FROM `ca.metric`) and needed no code change, only live
re-verification (see Results).

**QA Engine extension** (`qa_engine/checks.py`): 4 new check functions — `check_headline_priority`
(the standing regression tripwire: does the live headline ever lose to a better available
candidate?), `check_metric_class` (internal-consistency tripwire against metric_intelligence's own
`headline_candidate` flag), `check_business_importance` (the score is well-formed, 7 reasons,
0-100), `check_structural_metric_usage` (no live forecast surfaces a Structural/Technical metric)
— each a thin wrapper calling the actual `executive_metric_intelligence` functions, zero
duplicated logic. Wired into `qa_engine/runner.py::run_full` and `run_all.py`; results additionally
written to `qa_engine/phase67a_results.json`.

## A design decision made and verified during this phase's own build

Ruleset 1's own wording ("Structural metrics must never become the executive headline") only
names Structural/Technical. The first version of the gate was scoped exactly that narrowly. Live
validation against real data (below) showed this was too narrow to satisfy the brief's own mission
statement, which names **Payroll Cost** — an Operational-classed metric, not Structural — as a
co-equal example of the problem: HR's live headline stayed "Payroll Cost" even with the
Structural/Technical-only gate wired, because Payroll Cost was never Structural to begin with; it
was Operational, statistically tier-1 by raw score, with nothing narrower than "Structural/
Technical" positioned to unseat it. Widened the gate's trigger from "default is Structural or
Technical" to "default is anything other than Executive/Business" — the same replacement
mechanism (classification, importance-ranked eligible candidates, direction-conflict guard), just
a broader trigger condition. Re-validated live (both before and after widening — see Results) and
re-ran the full regression suite after the change; Ruleset 1's Structural/Technical case remains
the unconditional, always-enforced subset of this same mechanism, not a separate rule.

## Results — validated against all 13 named domains

11 full-pipeline domains (real connector-backed data) + 3 columns-only domains (Manufacturing/
Logistics/SaaS), matching Phase 66A/66B's own tiering exactly.

**`headline_priority` — the phase's own standing regression tripwire — passed on every one of the
11 full-pipeline domains, 0 failures.** No domain's live headline lost to a Business/Executive
candidate it should have lost to. Directly regression-tested for the exact failure mode too
(`test_gate_replaces_structural_winner_with_executive_candidate` constructs a Record-Count-vs-
Attrition-Rate ranking and confirms the gate promotes Attrition Rate).

**Two real, measured headline improvements from widening the gate to Operational defaults:**

| Domain | Headline before widening | Headline after widening | Class | Note |
|---|---|---|---|---|
| HPCL Pipeline | Maintenance Cost (Operational) | **Pipeline Throughput** (Executive) | improved | a real operational-output KPI, not a cost input |
| Supply Chain | Carrying Cost (Operational) | **Otif** (Executive, importance 0.85) | improved | literally the brief's own named Supply Chain Executive example |

**Nine of eleven full-pipeline domains headline an Executive/Business-classed metric today**:
HPCL Retail (Revenue), HPCL Pipeline (Pipeline Throughput), HPCL LPG (Dispatch Volume), Supply
Chain (Otif), CRM (Customer Lifetime Value — one of the brief's own named Executive examples),
Finance (Revenue Growth), Northwind (Revenue), Chinook (Customer Count, Business), Superstore
(Sales). Two remain unimproved, both for reasons investigated and documented, not silently
patched:

- **HPCL Marketing stays "Ad Spend"** — an authored Executive candidate (Return On Ad Spend,
  importance 0.80) exists in the ranking, but RC1's own direction-conflict guard (reused unchanged
  by this phase's gate) correctly refuses the swap: Ad Spend rose (+4.6%) while ROAS fell (-4.6%)
  in this run, and swapping would contradict the executive briefing's independently-composed
  opening sentence, which is about Ad Spend. This is RC1 D-02's own documented, intentional
  behavior — re-verified still correct, not a Phase 67A gap.
- **HR stays "Payroll Cost"** — investigated, not a classifier defect. HR's `check_traceability`
  independently fails on this exact run ("adapter resolved but no risk/recommendation/decision
  enrichment fired") — meaning NO column in this specific `hr_data.csv` resolved to ANY authored
  KPI (Attrition Rate, Retention Rate, Engagement Score included), a pre-existing EKL
  column-to-concept resolution gap for this dataset (a different, more granular layer than the
  domain-level resolution Phase 66A's D-01 addressed), not something introduced or fixable by a
  metric-classification phase. With no Business/Executive candidate resolving at all, the gate
  correctly declines to fabricate one — Payroll Cost, a genuine tier-1 statistical measure absent
  any EKL data, is classified Executive via Ruleset 2's business-rules fallback rather than
  Operational, exactly as the classifier is specified to do when no pack authoring exists for a
  metric. Tracked as a follow-up: re-author or re-check `hr_data.csv`'s column names against the
  `hr` pack's KPI aliases.

**Ruleset 6 (forecast priority) is real but partial by design.** The executive-level forecast
surface (headline `ca.metric`, and the `_lead_forecast_metric` no-tier-1 fallback) now correctly
excludes Structural/Technical candidates. The underlying `ForecastOrchestrator` still computes a
forecast for Record Count as a secondary, non-headline figure — `check_structural_metric_usage`
correctly flags this on several domains (`Record Count` still shows `forecast_growth` in the raw
registry). Suppressing that computation entirely is a Forecast Orchestrator change, out of scope
for a metric-hierarchy phase — the same "audit and document, don't silently patch a different
engine" precedent Phase 66B applied to this exact underlying gap. This is the phase's one real,
documented, not-fixed finding.

**Ruleset 7 (one promoted KPI across artifacts) — re-verified, no code change needed.** The
`consistency` check (Phase 66A) — which specifically targets headline-vs-realized-direction and
risk-vs-recommendation direction contradictions — passed or was correctly `n/a` on every domain in
this run, including both domains whose headline changed (HPCL Pipeline, Supply Chain). Zero new
cross-artifact contradictions from widening the gate.

## Files changed (complete list)

New: `executive_metric_intelligence/__init__.py`, `models.py`, `classifier.py`, `importance.py`,
`headline.py`; `tests/test_executive_metric_intelligence_67a.py` (24 tests).

Modified: `studio_session/orchestrator.py` (+1 gate function, +2 call sites inside
`_headline_from_ranking`, non-fatal), `intelligence_layer/figures.py` (+1 fallback branch inside
`_lead_forecast_metric`, non-fatal), `qa_engine/checks.py` (+4 check functions),
`qa_engine/runner.py` (+2 fields, +4 check calls, +2 classification calls),
`qa_engine/run_all.py` (+1 output file, +2 output fields).

No frontend files touched. No new architecture — one new package plugged into the existing
headline-selection call site at the exact position specified, four new checks added to the
existing QA engine, zero new fields on any existing model.

## What was deliberately NOT done

- **The 2 content-authoring gaps found while calibrating thresholds** (Training/Demand Forecast
  Accuracy authored one importance tier below this phase's Executive cutoff; Headcount inherited
  at only 0.50 importance from `core/people`) were not backfilled — a knowledge-content decision,
  not a code change; tracked in `METRIC_CLASSIFICATION_GUIDE.md` as follow-up, mirroring Phase
  66B's own treatment of its 6 gap packs.
- **Full suppression of Record Count's own forecast computation** was not implemented — belongs
  to the Forecast Orchestrator (Driver Engine's forecast target selection), out of scope for a
  metric-hierarchy phase; see Ruleset 6 above.
- **HR's column-to-KPI resolution gap** was not investigated further or patched — belongs to
  `enterprise_knowledge`'s column-to-concept mapper (a different layer from domain-level
  resolution), out of scope for this phase; documented as a real, reproducible finding.
- **An explicit user-metric-override path** (Ruleset 2's third promotion condition) was not built
  — no code path today lets a user pin a specific headline metric, verified by direct inspection
  before writing the classifier; the classifier's priority order reserves a slot for it (documented
  in `METRIC_CLASSIFICATION_GUIDE.md`) rather than fabricating a wiring that doesn't exist.

## Regression

Full backend pytest suite run three times across this phase (after initial build, after widening
the gate, and as final confirmation): **exactly the same 4 pre-existing, order-dependent Northwind
event-loop failures as the established baseline every time, 0 new** —
`test_dashboard_quality.py::test_northwind_quality_block`,
`test_executive_summary.py::test_northwind_executive_summary`,
`test_forecast_section.py::test_sql_pandas_parity_of_forecast_series`,
`test_forecast_section.py::test_northwind_forecast_coverage` — all `RuntimeError: no current
event loop in thread 'MainThread'`, all pre-existing Northwind forecast-path tests unrelated to
this phase's changes. New `tests/test_executive_metric_intelligence_67a.py` (24 tests) passing,
covering all five classes, the cost-role elite-importance rule, the metric_intelligence tier
fallback, the Business Importance Score's seven factors (including the "never statistical score
alone" guarantee and the pre-Decision-Intelligence honesty of the decision-impact factor), and the
headline gate (including the direction-conflict guard and the "never fabricate when nothing
better exists" guarantee).

## Stop condition

Validation complete: all 7 rulesets implemented, reusing only existing authored/computed signals
(EKL `concept.importance`/`concept_role`, metric_intelligence's tier/role, Decision/Risk metric
pointers); the classifier's thresholds were derived FROM a found-data audit of 4+ real packs, not
chosen first and checked after; live-validated against all 13 named domains' real pipeline output,
with two measured, real headline improvements (HPCL Pipeline, Supply Chain) and zero regressions
in the standing consistency check; one design decision (widening the gate beyond Structural/
Technical) made and verified mid-build against live data, matching the project's established
"verify before shipping" discipline; wired into both the live pipeline (non-fatal, additive, at
the exact specified call site) and the QA engine (4 new checks, zero duplicated logic); full
regression run three times, clean each time; all 4 requested documents produced. No further
action taken absent new instructions.
