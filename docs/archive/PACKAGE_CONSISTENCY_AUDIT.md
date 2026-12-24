# Full Package vs Single Artifact Consistency Audit

**Status: READ-ONLY audit. No production code was modified.** Companion reports:
[PACKAGE_PIPELINE_TRACE.md](PACKAGE_PIPELINE_TRACE.md),
[ANALYTICS_DIFFERENCE_MATRIX.md](ANALYTICS_DIFFERENCE_MATRIX.md),
[CANONICAL_ANALYSIS_REUSE.md](CANONICAL_ANALYSIS_REUSE.md),
[PACKAGE_AUDIT_GO_NO_GO.md](PACKAGE_AUDIT_GO_NO_GO.md).

## Objective

Determine whether generating **Dashboard only**, **Memo only**, **Presentation only**, and
**Full Package** produces identical analytics, or whether any stage recomputes reasoning.

## Method

Four independent studio sessions were opened on the **same dataset** (`/app/data/hr_data.csv`,
the HR canonical domain) via `studio_session.create_session` / `apply_message`, driving each of
the four generation modes with an otherwise-identical prompt ("... on payroll cost"):

| Mode | Message | Action classified |
|---|---|---|
| `dashboard_only` | "build a dashboard on payroll cost" | `GENERATE`, surface=dashboard |
| `memo_only` | "build a memo on payroll cost" | `GENERATE`, surface=memo |
| `presentation_only` | "build a presentation on payroll cost" | `GENERATE`, surface=presentation |
| `full_package` | "build the full package on payroll cost" | `PACKAGE` |

Script: `services/backend/ci/package_consistency_audit.py` (new, standalone, not wired into any
production path — imports `studio_session` directly and dumps the `CanonicalExecutiveAnalysis`
fields plus the persisted surface schemas to JSON for diffing). Run inside `aibi_backend` via
`python -m ci.package_consistency_audit`. Raw output preserved at
`services/backend/ci/package_consistency_result.json`.

## Headline finding

**The Canonical Analysis itself is never recomputed differently — it is byte-identical across
all four modes.** Every difference this audit found lives downstream, in the
governance/consistency/narrative-thesis layers that consume the canonical analysis, not in the
canonical analysis itself.

## Summary of findings

| # | Difference | Classification | Root module |
|---|---|---|---|
| 1 | Headline metric, ranking, forecasts, narrative authority, decision package, evidence graph, outcome model, execution plan — identical in all 4 modes | **Expected — no difference** | `studio_session/orchestrator.py::_build_canonical_analysis` |
| 2 | Underlying rendered figures (KPI value/delta/forecast) — identical wherever the same figure appears, in all 4 modes | **Expected — no difference** | `query_dashboard`, `schema_assembler/memo_builder`, `query_presentation` (all read the same `bundle.figures`) |
| 3 | Governance verdict severity differs sharply by mode for the SAME analysis (dashboard-only quarantined at 58/100 with 1 critical contradiction; memo-only and presentation-only pass clean at 98–99/100; Full Package quarantines all three surfaces together at 19/100 with 2 critical contradictions) | **Unexpected — governance/consistency layer, not the analysis** | `enterprise_narrative/executive_insight.py` (independent per-surface insight recompute) → `fact_registry/consistency.py` (cross-surface checks) → `governance_gate/gate.py::enforce_governance` (shared verdict, contagion) → `governance_gate/quarantine.py` (strips decisionLayer content) |
| 4 | Executive Story Thesis confidence and recommended next step differ by mode (dashboard-only: confidence 0.432, "Conduct a Compensation Review"; memo-only / presentation-only / Full Package: confidence 0.83, "Build secondary Payroll Cost drivers…") | **Unexpected — narrative-thesis layer, not the analysis** | `studio_session/orchestrator.py::_inject_from_canonical`, narrative-graph source-preference (`source = pres or dash or memo`) |
| 5 | Multi-surface consistency repair (`verify_consistency`, `verify_rendered_consistency`, `verify_session_forecast_consistency`, `_verify_no_contamination`) runs only for `PACKAGE`, never for single-surface `GENERATE` | **Expected by design, but a latent asymmetry** — no observed defect on this dataset, flagged as a structural risk | `studio_session/orchestrator.py` (PACKAGE branch only, lines ~177–189) |

See [ANALYTICS_DIFFERENCE_MATRIX.md](ANALYTICS_DIFFERENCE_MATRIX.md) for the full field-by-field
matrix and exact captured values, and [PACKAGE_PIPELINE_TRACE.md](PACKAGE_PIPELINE_TRACE.md) for
the step-by-step execution trace that produced each finding.

## What this means in plain terms

- If you ask the platform to build a Dashboard, then separately a Memo, then separately a
  Presentation, all on the same data — **the business reasoning behind them (the metric picked,
  its forecast, its root cause, its recommended action, its evidence graph) is identical every
  time.** The platform is not making up a different story per surface.
- **What differs is how much of that story survives to the screen**, and how confident the
  summary thesis claims to be — because the governance gate that decides "is this surface safe
  to show narrative on" runs independently per mode, and a single surface's internal
  self-contradiction can (a) quarantine that surface alone in single-surface mode, or (b)
  quarantine the *entire* Full Package — including two surfaces that were perfectly clean on
  their own — because Full Package's gate evaluates all three surfaces as one unit.
- The one number in this run that visibly changed depending on mode — the Story Thesis
  `confidence` field and its stated next action — changed because the thesis is built from
  whichever ONE surface happens to exist (`presentation > dashboard > memo`), not from a
  mode-independent source.

## Success criteria — self-check

- [x] Every analytical difference identified — see matrix.
- [x] Every difference has a root cause, traced to a specific module (table above; deep trace in
      PIPELINE_TRACE).
- [x] Rendering-only differences separated from analytics differences — none of the differences
      found are pure rendering; all five are either "no difference" or genuine
      governance/narrative-layer divergence (never a change in `ca.metric`, `ca.forecasts`,
      `ca.decision_package`, `ca.root_cause`, `ca.evidence_graph`, `ca.outcome_model`, or
      `ca.execution_plan`).
- [x] Number of Canonical Analysis executions measured — see CANONICAL_ANALYSIS_REUSE.md
      (1 build for Full Package, shared across 3 surfaces; 1 independent build per standalone
      single-surface action).
- [x] No production code changes — only a new, standalone audit script was added.

**No analytics-engine fix is proposed here** (out of scope per mission brief). Findings 3 and 4
are real, user-visible, and traced to exact modules — a future mission could decide whether the
governance gate's all-or-nothing contagion across a package, and the thesis's single-surface
source preference, are working as intended.
