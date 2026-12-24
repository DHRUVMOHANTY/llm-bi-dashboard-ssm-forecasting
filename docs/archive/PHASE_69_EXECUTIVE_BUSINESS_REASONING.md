# Phase 69 — Executive Business Reasoning Engine (EBRE): master report

## Mission

The platform's UI, Knowledge Packs, Semantic Resolution, Business Plausibility, Executive QA,
Forecasting and Dashboard generation were declared mature. The remaining weakness named by this
mission: dashboards are statistically correct but not strategically intelligent — metric-centric
instead of business-centric, with money (Payroll/CLV/Revenue/Cost) dominating regardless of
business importance, duplicated reasoning, meaningless percentages, generic recommendations, and
KPIs analysed independently rather than as a connected business system.

Constraint (unchanged from every prior phase this session): **no LLM reasoning, no AI-generated
business decisions, no heuristic prompt engineering, no hardcoded per-metric exceptions**. Every
module either reads an authored Knowledge Pack fact or an already-computed platform artifact and
derives its output through a named, deterministic rule.

## Architecture — one new layer, inserted, nothing else moved

```
Dataset -> Semantic Parser -> Enterprise Knowledge -> Canonical Analysis -> Business Plausibility
        -> Executive Business Reasoning Engine (NEW, this phase)
        -> Decision Intelligence -> Executive QA -> Dashboard
```

`executive_business_reasoning/` (new package, `services/backend/`) — 12 modules matching the
mission's own numbering, plus `models.py` (contracts), `_common.py` (shared resolution/observation
helpers every module builds on), and `reasoner.py` (the `reason()`/`refresh_contradictions()`
orchestration entry points, mirroring `business_plausibility.validator`'s non-fatal, additive
shape exactly).

Wired into `studio_session/orchestrator.py`: `reason()` runs immediately after Phase 66B Business
Plausibility validate/sanitize (before root-cause/narrative/decision-chain reasoning), storing onto
a new `CanonicalExecutiveAnalysis.reasoning` field. `refresh_contradictions()` re-runs Module 9 a
second time once `decision_package` exists (a contradiction between the FINAL recommended action
and the observed KPI trend can only be checked once that final action exists) — the same two-pass
enrichment precedent already used by `narrative_enrichment`'s concept resolution (Phase 55B).

A new `qa_engine.checks.check_executive_reasoning` surfaces every EBRE contradiction and every
below-floor insight score as a QA finding, wired into `qa_engine.runner.run_full` alongside the
existing 23 checks.

## What each module actually does (and what it reuses rather than reinvents)

1/2. **Objective Engine + Priority Hierarchy** — every pack may author an explicit
   `executive_objectives` block in `narratives.json` (HR/CRM/Marketing/Manufacturing/Finance now
   do, authored this phase with the mission's own literal objective names); every other domain gets
   objectives DERIVED from the same authored `concept_role` vocabulary every other engine already
   reads (a role→objective label map — domain-general, not metric-named). Priority tiers
   (Primary/Secondary/Supporting/Diagnostic) are DERIVED from the same authored `importance` score
   `executive_metric_intelligence` already consults, reusing its own EXECUTIVE/BUSINESS importance
   thresholds so this hierarchy can never disagree with the headline gate.
3/4. **Cross-KPI Reasoning + Business Causal Graph** — the causal graph wraps the SAME authored
   `kpi_dependency_graph` v2.0 activated as Ruleset 8; cross-KPI reasoning matches a target KPI and
   each causally-related neighbor against 5 domain-general archetypes keyed on
   `concept_role`/`polarity` (`growth_at_cost`, `growth_with_retention_risk`, `efficiency_gain`,
   `compounding_decline`, `isolated_weakness`) — never a hardcoded metric pairing, and never fires
   across KPIs the pack itself didn't relate.
5. **Strategic Pattern Detection** — classifies a metric's own historical series into one of 10
   named shapes (acceleration/deceleration/plateau/recovery/expansion/contraction/efficiency
   gain-loss/structural shift/volatility) via deterministic period-over-period delta and
   coefficient-of-variation arithmetic — no LLM, no fitted model.
6. **Driver Attribution** — wraps the existing `driver_engine.Driver` objects with a Mechanism
   clause built from the target's authored causal-graph PARENTS and their currently-observed move.
   Deliberately bounded to the KPI level (the mission's own dimension-SEGMENT example — "Payroll
   growth concentrated in IT, evidence: headcount +12% in IT" — would need a segment-level
   cross-metric join `driver_engine`/`entity_intelligence` cannot do; see `DRIVER_REASONING_REPORT`
   from v2.0 for the same architectural finding, re-confirmed here rather than re-litigated).
7. **Opportunity Ranking** — ranks the SAME `Risk`/`Recommendation` objects Phase 29B.2/29B.3
   already compute by a named weighted sum (Business Impact 0.35, ROI proxy 0.25, Strategic
   Importance 0.25, Confidence 0.15).
8. **Recommendation Generator** — enriches the SAME forecast-aware `Recommendation` objects with a
   Business Lever: the highest-importance authored PARENT of the target metric (a controllable
   variable, not the lagging target itself) — falls back to the target's own polarity-driven verb
   only when the causal graph has no parent coverage.
9. **Business Contradiction Engine** — two concrete, deterministic checks matching the mission's
   own named examples: inverse-polarity related KPIs moving the same raw direction, and a
   narrative claiming unqualified "healthy/strong/robust growth" while an authored profit-role KPI
   is actually declining. Detection-only, matching Rulesets 3-5's established precedent.
10. **Executive Story Builder** — pure assembly of the mission's 6 questions from material every
   other module already computed; generates no new reasoning.
11. **Insight Quality Scoring** — 8 named dimensions per insight; `non_repetition` catches an EXACT
   duplicate sentence, `novelty` catches a PARAPHRASED duplicate via token-Jaccard similarity
   against every insight already scored in the same batch — deterministic, not an embedding model.
12. **Executive Language Rules** — a bounded lint (banned generic phrases, naked-percentage
   detection) — deliberately NOT a retrofit of the full typed `fact_registry.labeling` system
   (scoped as a separate follow-up in v2.0's `PERCENTAGE_VALIDATION_REPORT.md`; still true here).

## Bugs found and fixed during smoke-testing (before shipping, same discipline as every prior phase)

1. **`_matches` normalization bug** — a Concept's display name ("Attrition Rate") and its raw
   Finding.column/concept_id ("employee_attrition_rate") are different strings; the original
   matcher only compared literal equality, so cross-KPI/driver-evidence lookups silently found
   nothing for any multi-word KPI. Fixed by normalizing (lowercase, `_`→space) and matching against
   the concept's id/name/aliases, not just the raw passed-in string.
2. **`resolve_concept` over-narrow KPI gating** — the two-pass KPI→concept lookup this module reuses
   from `executive_metric_intelligence.classifier` requires the metric be a formal `kpis.json`
   entry; HR's own `payroll_cost` — a `kpi_dependency_graph` node and ontology concept, exactly the
   metric this whole mission is about — is NOT itself a `kpis.json` KPI, so it resolved to `None`
   everywhere. Fixed with a fallback direct-ontology lookup (id/name/alias) so EBRE reasons over the
   CONCEPT layer, a strict superset of the KPI layer.

Both were caught by direct smoke-testing against the real HR pack before any regression run, not
discovered later — see `EXECUTIVE_INTELLIGENCE_V2_REPORT.md`'s "self-caught regressions" precedent
for why this discipline matters in this project.

## Validation

- 20 new unit tests (`tests/test_executive_business_reasoning_69.py`), all passing, against the
  REAL HR Knowledge Pack (via `narrative_adapter_for(..., force_enabled=True)`), not a synthetic
  stand-in pack.
- `qa_engine.run_all` across all 14 domains: the new `executive_reasoning` check ran live on every
  domain (13 pass, 1 partial — see `BUSINESS_REASONING_REPORT.md` for the one genuine live finding
  on HPCL Pipeline). Every pre-existing check's pass/fail state is unchanged from the v2.0 baseline.
- Full backend pytest regression: see `EXECUTIVE_INTELLIGENCE_V2_REPORT.md`'s established baseline
  (4 pre-existing Northwind failures); this phase's regression run is reported in
  `INSIGHT_QUALITY_REPORT.md`'s validation section with the exact same baseline confirmed unchanged.

## Live screenshot verification

`C:\aibi_cap\hr_dashboard_phase69.png` — a live HR dashboard generated through the actual Studio
API (`POST /api/studio/session` on `/app/data/hr_data.csv`) after restarting `aibi_backend` to pick
up the new `narratives.json` authoring. Confirms: (a) the platform is fully healthy end-to-end with
all Phase 69 code deployed — 9 widgets, forecast, decision card, confidence breakdown all render;
(b) per the mission's own explicit "DO NOT redesign the UI" instruction, nothing changed visually —
this is the byte-compatible existing dashboard, with EBRE computing underneath it (verified
separately via `qa_engine`/pytest/direct calls), not a new UI surface.

Two honestly-noted, PRE-EXISTING observations from this screenshot, neither introduced by or in
scope for this phase: (1) the quick-generate Studio path's headline still reads "Payroll Cost Has
Plateaued," reproducing exactly v2.0's own documented no-adapter residual gap (`DOMAIN_ANALYTICS_
QUALITY_REPORT.md`) — this dashboard-generation route runs without `EKL_NARRATIVE_ADAPTER` forced
on, same as this environment's real default; (2) several KPI tiles show implausible values (e.g.
"8869.9%") — this is the EXACT pre-existing data-quality example already named verbatim in
`business_plausibility`'s own test fixture docstring ("the mission brief's own headline example
(Retention = 8869%)"), coming from a rendering path this phase did not touch. Neither observation
is a Phase 69 regression; both are called out here rather than silently cropped out of the
screenshot.

## Deliverables

`executive_business_reasoning/` (13 files), 5 Knowledge Pack `narratives.json` edits (HR, CRM,
Marketing, Manufacturing — appended; Finance — created fresh, the pack previously had none),
`studio_session/canonical_analysis.py` + `orchestrator.py` wiring, `qa_engine/checks.py` +
`runner.py` wiring, `tests/test_executive_business_reasoning_69.py`. Reports: this file,
`BUSINESS_REASONING_REPORT.md`, `CROSS_KPI_RULES.md`, `OBJECTIVE_HIERARCHY.md`,
`DECISION_TEMPLATES.md`, `CAUSAL_GRAPH_REPORT.md`, `INSIGHT_QUALITY_REPORT.md`.

## What was deliberately not done

Ordered per-domain cross_kpi_rules/decision_templates hand-authored for all 14 domains (only the
5 the mission explicitly named got hand-authored `executive_objectives`; every other domain uses
the generic role-derived fallback — deliberately, to avoid re-authoring 9 more packs by hand within
this phase's budget without dedicated review); segment-level driver mechanisms (architecturally
out of reach of `driver_engine`/`entity_intelligence` today, per v2.0's own finding); Data
Quality/Narrative Consistency as EBRE inputs (these are decision_intelligence confidence factors,
not an EBRE concern — out of this phase's scope); a full retrofit of the typed
`fact_registry.labeling` system for Module 12 (bounded lint only, matching v2.0's own scoping).
