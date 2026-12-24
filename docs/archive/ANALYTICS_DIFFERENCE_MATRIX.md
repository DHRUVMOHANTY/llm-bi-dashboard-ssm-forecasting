# Analytics Difference Matrix

Companion to [PACKAGE_CONSISTENCY_AUDIT.md](PACKAGE_CONSISTENCY_AUDIT.md). Raw source:
`services/backend/ci/package_consistency_result.json`, produced by
`services/backend/ci/package_consistency_audit.py` against the HR canonical dataset
(`/app/data/hr_data.csv`, headline metric "Payroll Cost").

Legend: **Expected** = rendering/formatting only, no analytics change. **Unexpected** =
analytics-adjacent content (governance verdict, narrative confidence, recommendation visibility)
changed for reasons other than the underlying data.

## A. Canonical Analysis fields (`ca`) — Step 2 of the mission

| Field | dashboard_only | memo_only | presentation_only | full_package | Classification |
|---|---|---|---|---|---|
| `ca.metric` | Payroll Cost | Payroll Cost | Payroll Cost | Payroll Cost | Expected (identical) |
| `ca.ranking` top 5 (name/tier/score) | Payroll Cost(1,88.0), Record Count(2,68.0), Cost Per Hire(4,30.0), Employee Engagement Score(4,30.0), Performance Rating(4,30.0) | identical | identical | identical | Expected (identical) |
| `ca.forecasts["Payroll Cost"]` | model=damped_trend_fallback, forecast[0..2]=[666988163.01, 664780717.88, 662794017.26], horizon=12 | identical | identical | identical | Expected (identical) |
| `ca.forecasts["Record Count"]` | [91.118, 91.202, 91.278], horizon 12 | identical | identical | identical | Expected (identical) |
| `ca.narrative_authority` (archetype/headline) | strategic_stagnation / "Payroll Cost Has Plateaued" | identical | identical | identical | Expected (identical) |
| `ca.decision_package` (recommended_action / sufficient) | "Conduct a Compensation Review" / true | identical | identical | identical | Expected (identical) |
| `ca.evidence_graph` (nodes/edges/traceability) | 11 / 10 / 100 | identical | identical | identical | Expected (identical) |
| `ca.outcome_model` (expected_outcome/confidence/uncertain) | "Payroll Cost growth resumes slowly…" / Low / true | identical | identical | identical | Expected (identical) |
| `ca.execution_plan` (owner/validation_first/n_actions) | Strategy / true / 4 | identical | identical | identical | Expected (identical) |
| `ca.reasoning` (objective/contradictions) | null / 0 | identical | identical | identical | Expected (identical) |
| `ca.story_thesis_headline` (cached on `ca`) | "Payroll Cost Has Plateaued" | identical | identical | identical | Expected (identical) |

**Every field of the Canonical Analysis itself is identical across all four modes.** This is the
direct, empirical answer to the mission's central question: dashboard-only, memo-only,
presentation-only, and Full Package do not run different business reasoning — they run the
exact same `_build_canonical_analysis()` function, once each, and get the same answer every time
on this dataset.

## B. Rendered figures — Step 3 of the mission

| Metric | Field | dashboard_only | memo_only | presentation_only | full_package | Classification |
|---|---|---|---|---|---|---|
| Payroll Cost | value | 9,077,772,916.0 | 9,077,772,916.0 | 9,077,772,916.0 | 9,077,772,916.0 | Expected (identical) |
| Payroll Cost | delta_pct | 11.9 | 11.9 | 11.9 | 11.9 | Expected (identical) |
| Payroll Cost | forecast_value | 651,840,908.42 | 651,840,908.42 | 651,840,908.42 | 651,840,908.42 | Expected (identical) |
| Payroll Cost | forecast_growth | -6.3% | -6.3% | -6.3% | -6.3% | Expected (identical) |
| Record Count | value / delta_pct | 1,200.0 / 3.3 | 1,200.0 / 3.3 | 1,200.0 / 3.3 | 1,200.0 / 3.3 | Expected (identical) |
| Cost Per Hire | value / delta_pct | 85,372.30 / 1.2 | 85,372.30 / 1.2 | 85,372.30 / 1.2 | 85,372.30 / 1.2 | Expected (identical) |

No numeric drift was observed between any surface, in any mode, for this dataset. The
`verify_rendered_consistency` repair gate (PACKAGE-only) had nothing to repair here — see
Finding 5 in the main audit for why this is a latent risk rather than a proven-safe guarantee.

## C. Governance / decision-layer surface — Steps 3–4 of the mission

| Field | dashboard_only | memo_only | presentation_only | full_package (all 3 surfaces) | Classification |
|---|---|---|---|---|---|
| `governanceVerdict.quarantined` | **true** | false | false | **true** | **Unexpected** |
| `governanceVerdict.consistencyScore` | **58** | 98 | 99 | **19** | **Unexpected** |
| `governanceVerdict.criticalContradictions` | **1** | 0 | 0 | **2** | **Unexpected** |
| `decisionLayer.briefing/drivers/risks/recommendations/forecastOutlook` present? | **No (stripped)** | Yes | Yes | **No (stripped, all 3)** | **Unexpected** (downstream of the row above) |
| top-level `recommendations` / `risks` / `drivers` widgets | **[] (stripped)** | populated | populated | **[] (stripped, all 3)** | **Unexpected** (same cause) |
| `storyThesis.confidence` | **0.432** | 0.83 | 0.83 | 0.83 | **Unexpected** |
| `storyThesis.whatToDo` | **"Conduct a Compensation Review."** | "Build secondary Payroll Cost drivers so the outlook does not rest on IT." | same as memo | same as memo | **Unexpected** |

Root cause for every row in section C is traced in
[PACKAGE_CONSISTENCY_AUDIT.md](PACKAGE_CONSISTENCY_AUDIT.md) (Findings 3–4) and
[PACKAGE_PIPELINE_TRACE.md](PACKAGE_PIPELINE_TRACE.md). In one sentence: an independent,
per-surface insight-recompute in `enterprise_narrative/executive_insight.py` disagrees with the
canonical Figure Registry for two metrics (Record Count, Cost Per Hire); the disagreement is
healed for display purposes but is still logged as a "critical contradiction," which
`governance_gate/gate.py::enforce_governance` uses to quarantine whichever surfaces are in scope
for that call — one surface in single-surface mode, all three at once in Full Package — and
quarantine strips the richer decisionLayer content, which is also what the Story Thesis reads
from when computing its confidence and recommended action.

## D. Identity / contamination fields — Step 3 of the mission

| Field | dashboard_only | memo_only | presentation_only | full_package | Classification |
|---|---|---|---|---|---|
| `datasetId` | csv:/app/data/hr_data.csv | identical | identical | identical | Expected (identical) |
| `bundleId` | differs per session (new bundle build each independent session) | differs | differs | differs | **Expected** — each `create_session()` call is a fresh session with its own bundle instance; `bundleId` is an object identity tag, not an analytics value, and is never compared across independent sessions. Within ONE Full Package action, all three surfaces share one `bundleId` (verified by `_verify_no_contamination`). |

## What was NOT found

- No difference in headline metric selection logic between modes.
- No difference in forecast model, forecast values, or forecast horizon between modes.
- No difference in root-cause / narrative archetype between modes.
- No difference in the underlying rendered KPI numbers between modes (on this dataset).
- No evidence that Full Package recomputes analytics independently per surface — it demonstrably
  reuses one `ca` object for all three `_generate()` calls (confirmed by identical `ca` output
  above, and by direct code reading of the PACKAGE branch in `orchestrator.py`).
