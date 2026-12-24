# Business Analytics Refinement Report — v1.2

## Method: acted as a business analyst against the live Studio, not the codebase

Every finding in this phase was discovered by generating real dashboards/memos/presentations
through the running Studio (`http://localhost:3000`, backend at `:8000`) against real datasets —
HR, Northwind, Chinook, Superstore, HPCL packs — and reading the output the way an executive
would, before touching any code. Screenshots were captured with headless Edge for the
before/after HR memo and dashboard (see `VERSION_1_2_REPORT.md` for the full list). Only after a
real defect was confirmed live was the responsible module identified and fixed. Nothing in this
phase was fixed speculatively against hypothetical input.

## Mission and scope discipline

Reasoning engine, executive intelligence, QA, metric hierarchy, business plausibility, canonical
analysis, and knowledge resolution were declared stable — not redesigned. Every fix below is a
bounded wording/suppression/exposure change on top of the existing pipeline; no new analytics, no
LLM, no architecture change.

## Task 1 — Executive Narrative Refinement (evidence validator)

**Found live**: generating a Full Package for the `hr_data` dataset produced the headline
**"Workforce Health And Capability Has Plateaued"** with executive position "...workforce health
and capability has held broadly flat over the period" — directly beneath a root-cause summary
that honestly says *"insufficient dimensional data for an entity-level explanation."* The
narrative asserted a **capability** judgement — one of the mission's own named forbidden
inferences — with zero supporting evidence. Root cause: `knowledge/organizations/generic/hr/
narratives.json`'s authored `metric_noun: "workforce health and capability"` is grounded into
EVERY archetype's headline by `semantic_enrichment/narrative_ground.py::ground_narrative()`,
including `strategic_stagnation`/`mixed_picture` — the two archetypes the taxonomy itself already
defines as "no reliable single driver" (Phase 36.2/36.6).

**Fix**: new module `executive_narrative/evidence_language.py` — a deterministic
`needs_downgrade(archetype, text)` gate. It flags 7 mission-named inferential terms (capability,
productivity, leadership, customer loyalty, market leadership, operational excellence, maturity)
and downgrades ONLY when the archetype is one of the two "no reliable driver" archetypes. On
downgrade, `ground_narrative()` falls back to the literal metric name and appends an honest
caveat, in the mission's own worked-example shape:

> "Payroll Cost has held broadly flat over the period. Evidence supports a change in Payroll
> Cost; current data cannot determine whether this reflects capability — that would require
> additional driver-level evidence."

**Live result** (HR, re-generated): headline is now **"Payroll Cost Has Plateaued"** — the
inferential claim is gone, the literal, evidenced metric leads. Verified via screenshot
(`hr_memo.png` → `hr_memo_v2.png`). A confident, single-driver archetype (growth/decline) is
never gated — its language is earned by a real entity-level cause, not asserted without one.

## Task 4/8 — Confidence Explainability + Executive Explainability Card

**Found live**: `decision_intelligence/confidence.py::decision_confidence()` already computes a
full breakdown — score, label, forecast/entity/risk/opportunity components, itemized reasons —
but `decision_intelligence/surface_adapter.py::leadership_decision_card()` (the ONE card every
surface — dashboard, memo, presentation, decision slide — actually renders) discarded everything
except the raw score and label:
```
{"confidence": 42.9, "confidenceLabel": "Low"}   # every reason/component dropped
```
The Studio genuinely had no way to show *why* a decision was Low confidence, only the number —
exactly the "43% alone" anti-pattern the mission names.

**Fix**: new module `decision_intelligence/explainability.py`:
- `confidence_explanation()` — Level + Reasons (already-computed, just exposed) + Evidence
  Strength (Strong/Moderate/Weak per component, from the same 0–100 scores) + How To Improve (a
  deterministic suggestion per weak component — e.g. weak causal evidence → "Add dimensional/
  entity-level data… so a root cause can be attributed instead of inferred").
- `explainability_card()` — the full what/why/evidence/confidence/business-impact/action/
  expected-outcome/risk/data-limitations/missing-evidence chain the mission's Task 8 names,
  assembled from fields the package already carries. `dataLimitations` always states a fact
  ("No material data limitations identified…") rather than an empty string when there is
  genuinely nothing to flag.
- `leadership_decision_card()` now attaches both as additive keys (`confidenceExplanation`,
  `explainabilityCard`) — the pre-existing `confidence`/`confidenceLabel` fields are untouched.
- **Frontend**: `LeadershipDecisionCard.tsx` gained a "Why This Confidence Level" / "How To
  Improve" section (new type `ConfidenceExplanationSchema` in `shared/schema_types/decision.ts`)
  so the breakdown is actually visible, not just present in the API response.

**Live result**: HR memo/dashboard now show, beneath "Confidence Derived From":
> **WHY THIS CONFIDENCE LEVEL** — No statistically reliable entity-level cause — directional
> confidence is limited. Forecast confidence is available (72/100), used only to corroborate.
> Limited opportunity sample — no material growth signal to corroborate the action. Confidence
> label held at the diagnosis: no reliable cause caps it below High.
> **HOW TO IMPROVE** — Add dimensional/entity-level data (department, region, segment, product)
> so a root cause can be attributed instead of inferred. Add more granular entity/segment data so
> opportunity scoring has a larger sample.

Verified via screenshot (`hr_memo_v3.png`, `hr_dashboard_v2.png`).

## Task 6 — Structural Metric Suppression

**Found live**: Northwind's and Chinook's executive dashboards rendered a **"Projected Record
Count (per month)"** KPI tile — a raw row-count forecast presented as an executive number,
confirmed by directly invoking `query_dashboard.build_query_dashboard` against both connector
configs before any fix. Root cause: two separate gaps —
1. `dashboard_intelligence/section_planner.py::plan_kpis()`'s `_eligible()` gate (the executive
   KPI row selector) never consulted Phase 67A's own `classify_metric()` — it only excluded
   per-unit/ratio/demoted-vanity-count roles, none of which catch "Record Count" by name.
2. `query_dashboard/builder.py::_render_forecast_section()`'s per-measure loop explicitly
   comments "incl. all counts" — every forecasted measure, Record Count included, got a
   "Projected {m}" tile with no structural/technical filter at all.

**Fix**: both call sites now consult `executive_metric_intelligence.classify_metric()` (Ruleset
1's own name-pattern check, no adapter needed) via a small shared helper
(`_is_structural_or_technical`, independently duplicated in each file per this project's own
precedent) and skip Structural/Technical metrics entirely — from both the KPI row and the
forecast tile/chart.

**Live result** (re-verified after the fix, direct invocation): Northwind's tile list is now
`['Revenue', 'Customer Count', 'Order Count', 'Product Count', 'Projected Revenue (per month)',
'Projected Order Count (per month)']` — Record Count is gone. Chinook: `['Customer Count',
'Total', 'Projected Customer Count (per month)']` — same. Note: `qa_engine`'s pre-existing
Phase 67A check `structural_metric_usage` (a different, earlier stage — whether the Figure
Registry computed a forecast for a structural metric at all) still flags 4 domains; this is
correctly unaffected and pre-existing — the mission's own text explicitly permits Record Count to
"exist internally," only forbidding it from the executive *surface*, which this fix closes.

## Task 9 — Analytics QA

Six new checks added to `qa_engine/checks.py` (each reuses the actual rule implementation added
this phase, never re-deriving business judgment): `check_recommendation_domain`,
`check_prompt_dataset_alignment`, `check_forecast_explanation`, `check_business_language`,
`check_structural_metric_visibility`, `check_executive_evidence_chain`. Wired into
`qa_engine/runner.py::run_full()`. **Live result across all 14 domains: all six new checks pass
14/14** (one `executive_evidence_chain` partial failure was found and fixed live — see Task 8 —
before the final clean run). Full detail: `RECOMMENDATION_INTELLIGENCE_REPORT.md` §QA,
`VERSION_1_2_REPORT.md` §Task 9.

## What was deliberately NOT done

- **Cross-engine narrative consistency** (found live, out of scope): the HR dashboard's "so what"
  bullet reads "Payroll Cost growth is concentrated — IT alone drove 67% of the change MoM" (a
  Phase 29B.1 driver-engine finding) directly above a root-cause summary that says "insufficient
  dimensional data for an entity-level explanation" (a Phase 35 entity-intelligence finding) — two
  independently-correct engines producing an apparent contradiction. This is a cross-reasoning-
  engine consistency question, not a wording bug; fixing it would mean adjudicating between two
  stable, declared-off-limits reasoning engines. Documented here as a genuine v1.3 candidate, not
  silently patched.
- **A new "HR" owner type** for execution-plan actions (`execution_intelligence/models.py`'s fixed
  owner set has no HR type) — "Conduct a Compensation Review" now correctly falls back to
  "Strategy" per the module's own honest-fallback rule (39.12: never fabricate a department);
  adding a new owner type is a (small) architecture change, out of this phase's scope.
