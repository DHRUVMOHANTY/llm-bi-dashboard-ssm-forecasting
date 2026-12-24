# Archive Index

Every document below was a **completed, point-in-time deliverable** — a sprint report, audit,
benchmark, RFC, or phase write-up — for work that has already shipped and merged. None of it is
required reading to run or extend the platform day to day; that job now belongs to
[`../../DOCUMENT_INDEX.md`](../../DOCUMENT_INDEX.md) (root navigation),
[`../../PROJECT_HANDOVER.md`](../../PROJECT_HANDOVER.md) (living handover), and
[`../../SYSTEM_ARCHITECTURE_V2.md`](../../SYSTEM_ARCHITECTURE_V2.md) (current architecture).

Everything here is preserved, not deleted — read a group below only when you need the full
narrative behind one specific past decision.

**Original location:** every document listed was created and lived at the repository root before
being moved here. **Archive date** is given per group; "2026-07-22" marks this cleanup pass
(`FINAL PROJECT HANDOVER & DOCUMENTATION CLEANUP` mission) — anything dated earlier was already
archived in a prior session.

---

## 1. Enterprise Knowledge — domain audits & validation (Phase 51) — archived 2026-07-01/02

| Document | Description |
|---|---|
| PHASE_51A_ENTERPRISE_DOMAIN_AUDIT.md | Enterprise domain audit across generic industry packs |
| PHASE_51A_HPCL_DOMAIN_AUDIT.md | Dataset-based domain audit specific to HPCL |
| PHASE_51B_HPCL_RETAIL_DOMAIN_SPEC.md | Canonical domain spec: HPCL Retail (fuel-station retail) |
| PHASE_51B_HPCL_TERMINAL_LOGISTICS_DOMAIN_SPEC.md | Canonical domain spec: HPCL Terminal Logistics |
| PHASE_51C_ENTERPRISE_KNOWLEDGE_VALIDATION.md | Validation pass over the authored knowledge base |

**Historical purpose:** first pass at giving the platform real business-domain vocabulary — precursor to the Enterprise Knowledge Layer (EKL).

## 2. Enterprise Knowledge — embeddings & enrichment (Phase 53) — archived 2026-07-02

| Document | Description |
|---|---|
| PHASE_53_SEMANTIC_EMBEDDING_REPORT.md | Semantic embedding intelligence for EKL retrieval |
| PHASE_53A_KNOWLEDGE_ENRICHMENT_REPORT.md | Enterprise knowledge enrichment pass |

**Historical purpose:** introduced offline embedding-based recall (name + aliases only) into knowledge-pack matching.

## 3. Knowledge pack authoring (Phases 52–58C) — one report per pack — archived 2026-07-02/09

| Document | Description |
|---|---|
| HPCL_PACK_AUTHORING_REPORT.md | Phase 52 — first HPCL knowledge packs |
| HPCL_REFINERY_AUTHORING_REPORT.md | Phase 53C — Refinery Operations (GRM) pack |
| HPCL_PIPELINE_AUTHORING_REPORT.md | Phase 53B-1 — Pipeline Operations pack |
| HPCL_LPG_AUTHORING_REPORT.md | Phase 53D — LPG Operations pack |
| HPCL_AVIATION_AUTHORING_REPORT.md | Phase 53E — Aviation Fuels pack |
| HPCL_ASSET_MANAGEMENT_AUTHORING_REPORT.md | Phase 53F — Asset Management & Reliability pack |
| HPCL_SUPPLY_CHAIN_AUTHORING_REPORT.md | Phase 53G — Supply Chain & Distribution pack |
| HPCL_PROCUREMENT_AUTHORING_REPORT.md | Phase 53H — Procurement & Vendor Management pack |
| HPCL_ESG_HSE_AUTHORING_REPORT.md | Phase 53I — ESG / HSE / Sustainability pack |
| HPCL_FINANCE_AUTHORING_REPORT.md | Phase 53J — Finance & Commercial Intelligence pack (11th/final HPCL pack) |
| ENTERPRISE_CRM_AUTHORING_REPORT.md | Phase 53K — generic CRM pack |
| ENTERPRISE_MARKETING_AUTHORING_REPORT.md | Phase 53L — generic Marketing pack |
| ENTERPRISE_HR_AUTHORING_REPORT.md | Phase 53M — generic HR pack |
| LOGISTICS_AUTHORING_REPORT.md | Phase 58A — generic Logistics pack |
| MANUFACTURING_AUTHORING_REPORT.md | Phase 58B — generic Manufacturing pack |
| SAAS_AUTHORING_REPORT.md | Phase 58C — generic SaaS pack |
| ENTERPRISE_KNOWLEDGE_MATURITY_REPORT.md | Consolidated maturity baseline across all 19 packs |

**Historical purpose:** record of how each of the 19 industry/HPCL-specific Enterprise Knowledge Layer packs was authored and scored.

## 4. Business Context & Explainability (Phase 54A–54I) — archived 2026-07-05/06

| Document | Description |
|---|---|
| PHASE_54A_BUSINESS_CONTEXT_REPORT.md | Business Context Builder |
| PHASE_54B_NARRATIVE_ADAPTER_REPORT.md | Narrative Intelligence Adapter |
| PHASE_54C_NARRATIVE_WIRING_REPORT.md | Narrative Intelligence wired into narration |
| PHASE_54D_DECISION_WIRING_REPORT.md | Decision Intelligence wiring |
| PHASE_54E_STORYPLAN_WIRING_REPORT.md | StoryPlan Intelligence wiring |
| PHASE_54F_DASHBOARD_WIRING_REPORT.md | Dashboard Intelligence wiring |
| PHASE_54G_MEMO_WIRING_REPORT.md | Memo Intelligence wiring |
| PHASE_54H_RUNTIME_ACTIVATION_REPORT.md | Runtime activation & integration audit (one adapter/session → 5 consumers) |
| PHASE_54I_UNIFIED_EXPLAINABILITY_REPORT.md | One immutable provenance record (15 fields) across all consumers |

**Historical purpose:** built and wired the Narrative Adapter / Business Context system, off by default, into every executive surface.

## 5. EKL runtime enrichment (Phase 55A–55F) — archived 2026-07-07

| Document | Description |
|---|---|
| PHASE_55A_NARRATIVE_ENRICHMENT_REPORT.md | Narrative enrichment |
| PHASE_55B_CONCEPT_ENRICHMENT_REPORT.md | Concept-based narrative enrichment |
| PHASE_55C_DECISION_ENRICHMENT_REPORT.md | Decision enrichment |
| PHASE_55D_STORYPLAN_ENRICHMENT_REPORT.md | StoryPlan enrichment |
| PHASE_55E_DASHBOARD_ENRICHMENT_REPORT.md | Dashboard enrichment |
| PHASE_55F_MEMO_ENRICHMENT_REPORT.md | Memo enrichment |

**Historical purpose:** additive enrichment chain — memo/dashboard/StoryPlan/decision surfaces all gained EKL detail without changing any underlying figure.

## 6. Production readiness & utilization (Phase 56–57) — archived 2026-07-07/08

| Document | Description |
|---|---|
| PHASE_56A_PRODUCTION_READINESS_REPORT.md | GO decision: 1459/1460 tests pass with adapter on |
| PHASE_57A_ENTERPRISE_UTILIZATION_AUDIT.md | Audit of how much of EKL was actually being used |
| PHASE_57B_AUDIT_FIX_REPORT.md | Fixes for gaps found in 57A |

## 7. Executive Intelligence (Phase 59–62) — archived 2026-07-09/10

| Document | Description |
|---|---|
| PHASE_59A_CANONICAL_ANALYSIS_REPORT.md | One `CanonicalExecutiveAnalysis` per request, unifying dashboard/memo/presentation |
| PHASE_60A_EXECUTIVE_UX_REPORT.md | Executive UX & narrative polish |
| PHASE_60B_LAYOUT_OPTIMIZER_REPORT.md | Dashboard layout optimizer (fixed renderer orphan-slot bug) |
| PHASE_61A_EXECUTIVE_LANGUAGE_ENGINE_REPORT.md | `executive_narrator/elevate.py`, no fabricated causal clauses |
| PHASE_62B_EXECUTIVE_SLIDE_COMPOSER_REPORT.md | Slide composer — headline swap wiring |
| PHASE_62C_EXECUTIVE_NARRATIVE_DESIGNER_REPORT.md | Dedicated root-cause slide |

## 8. Phase 64A — Engineering Handover — archived 2026-07-22

| Document | Description |
|---|---|
| PHASE_64A_ENGINEERING_HANDOVER_REPORT.md | This phase's own completion report — produced the 10-PDF `HANDOVER/` package + `SYSTEM_MAP.pdf`, zero code touched |

## 9. Phase 65A/65B — Domain Intelligence & Business Reasoning — archived 2026-07-22

| Document | Description |
|---|---|
| PHASE_65A_DOMAIN_INTELLIGENCE_REPORT.md | Reasoning parity across knowledge packs — risk/rec engines now consult the Narrative Adapter uniformly |
| PHASE_65B_BUSINESS_REASONING_ENGINE_REPORT.md | Authored `typical_causes`/`leading_indicators` wired into enrichment |

## 10. Phase 66A — Executive QA Engine — archived 2026-07-22

| Document | Description |
|---|---|
| PHASE_66A_EXECUTIVE_QA_REPORT.md | `qa_engine/` — 14 domains, 88.1% avg quality score |
| EXECUTIVE_QUALITY_SCORECARD.md | Per-domain scorecard |
| QUALITY_DEFECT_REGISTER.md | Defect register feeding RC1's D-01/D-02 fixes |

## 11. Phase 66B — Business Plausibility Engine — archived 2026-07-22

| Document | Description |
|---|---|
| PHASE_66B_REPORT.md | 7 no-LLM rulesets, pre-Decision-Intelligence plausibility gate |
| BUSINESS_PLAUSIBILITY_REPORT.md | Plausibility scoring results |
| DOMAIN_CONSTRAINTS.md | Per-domain constraint rules |
| METRIC_VALIDATION_RULES.md | Metric-level validation rules |

## 12. Phase 67A — Executive Metric Intelligence — archived 2026-07-22

| Document | Description |
|---|---|
| PHASE_67A_EXECUTIVE_METRIC_INTELLIGENCE_REPORT.md | 5-class metric hierarchy from authored `concept.importance` |
| BUSINESS_IMPORTANCE_MODEL.md | Business Importance Score — Ruleset 3 |
| EXECUTIVE_METRIC_HIERARCHY.md | The 5-tier hierarchy itself |
| METRIC_CLASSIFICATION_GUIDE.md | How metrics get classified into it |

## 13. Phase 69 — Executive Business Reasoning Engine (EBRE) — archived 2026-07-22

| Document | Description |
|---|---|
| PHASE_69_EXECUTIVE_BUSINESS_REASONING.md | Master report — Plausibility → EBRE → Decision Intelligence |
| OBJECTIVE_HIERARCHY.md | Modules 1 & 2 — business objective hierarchy |
| CROSS_KPI_RULES.md | Module 3 — cross-KPI reasoning rules |
| CAUSAL_GRAPH_REPORT.md | Module 4 — business causal graph |
| DECISION_TEMPLATES.md | Module 8 — decision templates |
| BUSINESS_REASONING_REPORT.md | Modules 9 & 10 — cross-cutting validation |
| INSIGHT_QUALITY_REPORT.md | Module 11 + regression validation |
| OBJECTIVE_COVERAGE_REPORT.md | Business objective coverage |

## 14. Phase 70 — Analytics Evaluation & Benchmarking Framework — archived 2026-07-22

| Document | Description |
|---|---|
| PHASE_70_REPORT.md | Master report — deterministic auditor, 76 real dashboards, Readiness 58.5/100 |
| FAILURE_TAXONOMY.md | Step 2 — taxonomy of failure modes |
| DOMAIN_SCORECARDS.md | Step 3 — per-domain scorecards |
| MONEY_BIAS_REPORT.md | Step 4 — money-metric bias findings |
| HEADLINE_QUALITY_REPORT.md | Step 5 — headline quality scoring |
| EXECUTIVE_SCORECARD.md | Step 9 — executive-level scorecard |
| ANALYTICS_BENCHMARK.md | Step 10 — analytics benchmark results |
| SYSTEMIC_ISSUES.md | Step 11 — systemic issues found across domains |
| PLATFORM_READINESS.md | Readiness rollup |
| EVALUATOR_VALIDATION_REPORT.md | Audit of the evaluators themselves vs a 30-dashboard golden set; 2 real evaluator bugs fixed |

## 15. Phase 71 — Failure Attribution & Root Cause Analysis Engine — archived 2026-07-22

| Document | Description |
|---|---|
| PHASE_71_REPORT.md | Master report — 341 findings attributed to module/rule/repair |
| HEADLINE_TRACE_REPORT.md | Steps 1/3 — headline trace |
| FAILURE_ROOT_CAUSE_REPORT.md | Steps 2/4 — root-cause detail |
| ROOT_CAUSE_MATRIX.md | Step 3 — root-cause matrix |
| MODULE_IMPACT_REPORT.md | Step 5 — impact by module |
| RULE_IMPACT_REPORT.md | Step 6 — impact by rule |
| FAILURE_CASCADE_REPORT.md | Step 7 — cascading-failure analysis |
| PRIORITY_FIX_MATRIX.md | Steps 11/12 — prioritized fix matrix |
| RECOMMENDATION_TRACE_REPORT.md | Recommendation-path trace |

## 16. Analytics Quality Sprint 1 — Semantic Integrity — archived 2026-07-22

| Document | Description |
|---|---|
| SPRINT1_REPORT.md | Metric Semantic Integrity — root report |
| EXECUTIVE_QUALITY_SPRINT_REPORT.md | Companion sprint report — fixed `narrative_ground.py` ignoring the real headline metric |
| GO_NO_GO.md | GO/NO-GO decision for the sprint |
| SEMANTIC_REGISTRY.md | The semantic metric registry design (`semantic_registry/`) |
| UNIT_CLASSIFICATION.md | Unit / semantic-type classification rules |
| SEMANTIC_VALIDATION_RULES.md | Validation rules built on top of the registry |
| SEMANTIC_INTEGRITY_BENCHMARK.md | Benchmark results — plausibility 90.7 → 100 uniformly |

**Historical purpose:** classified every KPI's semantic type; fixed backwards percent-scaling (e.g. Attrition showing as 1154%).

## 17. Analytics Quality Sprint 2 — archived 2026-07-22

| Document | Description |
|---|---|
| SPRINT2_IMPLEMENTATION_REPORT.md | Master implementation report — fixed headline floor gap, recommendation blanking, slug collisions |
| HEADLINE_RANKING_AUDIT.md | Ranking audit (class-eligibility gate not fixable by weight tuning alone) |
| HEADLINE_RANKING_TRACE.md | Work Item 1 — ranking trace |
| RECOMMENDATION_PIPELINE_TRACE.md | Work Item 2 — recommendation pipeline trace |
| CORPUS_REGENERATION_REPORT.md | Work Items 3/5 — corpus regeneration |
| SCHEMA_VERSION_REPORT.md | Work Item 4 — schema version bump |
| SPRINT2_BEFORE_AFTER.md | Before/after comparison — Rec Validity 36% → 85.7% |

## 18. Shadow Ranking Validation & Production Integration — archived 2026-07-22

| Document | Description |
|---|---|
| SHADOW_RANKING_REPORT.md | Unwired offline test — 3/14 headlines would change under the new ranking |
| SHADOW_REGRESSION_REPORT.md | Regression pass on the shadow ranking |
| SHADOW_SCORE_ANALYSIS.md | Score-level analysis of shadow vs production |
| SHADOW_VS_PRODUCTION.md | Direct comparison |
| PRODUCTION_VS_SHADOW.md | Executive-facing comparison |
| PRODUCTION_INTEGRATION_REPORT.md | Wired Shadow Ranking's Decision C live; Accuracy/Bias held flat by design |
| RANKING_SENSITIVITY_ANALYSIS.md | Sensitivity analysis on ranking weights |

## 19. Evidence Graph, RFC-001 & RFC-003 (Decision Layer coherence) — archived 2026-07-22

| Document | Description |
|---|---|
| EVIDENCE_COVERAGE_REPORT.md | Additive `evidence_coverage/` side-channel; 14/14 headlines untouched |
| EVIDENCE_BEFORE_AFTER.md | Before/after coverage comparison |
| EVIDENCE_ROOT_CAUSE.md | Root-cause detail behind coverage gaps |
| KPI_EVIDENCE_MATRIX.md | Per-KPI evidence matrix |
| RENDERING_COHERENCE_AUDIT.md | Evidence-only audit — 4/14 domains incoherent, traced to `registry.lead_forecast_metric` + `plan_kpis` |
| DECISION_LAYER_COHERENCE.md | Decision-layer coherence scoring |
| RFC001_IMPLEMENTATION_REPORT.md | RFC-001 — optional `metric=` override; `forecastOutlook` coherence 69% → 100% |
| RFC001_BENCHMARK.md | RFC-001 benchmark |
| RFC001_REGRESSION.md | RFC-001 regression pass |
| PROMOTED_EVIDENCE_REPORT.md | RFC-003 — `promote_evidence()`; Driver/Risk/Rec ownership 66.7% → 100% |
| RFC003_IMPLEMENTATION.md | RFC-003 implementation report |
| RFC003_BENCHMARK.md | RFC-003 benchmark |
| RFC003_REGRESSION.md | RFC-003 regression pass |
| DRIVER_COVERAGE_REPORT.md | Driver evidence coverage |
| RISK_COVERAGE_REPORT.md | Risk evidence coverage |
| FORECAST_COVERAGE_REPORT.md | Forecast evidence coverage |

## 20. RFC-002 — Evidence Ownership Audit — archived 2026-07-22

| Document | Description |
|---|---|
| EVIDENCE_OWNERSHIP_AUDIT.md | Evidence-only audit; mismatches traced to `registry.lead_forecast_metric` — became RFC-003 |
| PIPELINE_CONSUMERS.md | Which pipeline stages consume which evidence |
| PROVENANCE_MATRIX.md | Provenance matrix across surfaces |
| ITEM3_IMPACT_ANALYSIS.md | Impact analysis for Repair Priority Item 3 |
| GO_NO_GO_ITEM3.md | GO/NO-GO on Repair Priority Item 3 |

## 21. Full Package vs Single Artifact Consistency Audit — archived 2026-07-22

| Document | Description |
|---|---|
| PACKAGE_CONSISTENCY_AUDIT.md | Read-only audit — Canonical Analysis identical across dashboard/memo/presentation/full-package; real divergence is downstream (governance quarantine contagion + mode-dependent Story Thesis source) |
| PACKAGE_AUDIT_GO_NO_GO.md | GO/NO-GO on the audit's findings |
| PACKAGE_PIPELINE_TRACE.md | Pipeline trace, full package vs single artifact |
| ANALYTICS_DIFFERENCE_MATRIX.md | Where (if anywhere) analytics values differ between surfaces |
| HEADLINE_DIFFERENCE_REPORT.md | Headline-level difference report |
| CANONICAL_ANALYSIS_REUSE.md | Ownership diagram — how one `CanonicalExecutiveAnalysis` is reused everywhere |
| COHERENCE_MATRIX.md | Cross-surface coherence matrix |

## 22. Dashboard UX Sprint — Smart KPI & Chart Picker — archived 2026-07-22

| Document | Description |
|---|---|
| SPRINT_REPORT.md | Sprint report — replaced blind free-text add-row with a searchable, badged, multi-select picker |
| SMART_PICKER_DESIGN.md | Design doc for the picker |
| SMART_PICKER_GO_NO_GO.md | GO/NO-GO for the UX sprint |
| CHART_DISCOVERY.md | Chart-type discovery/catalog design |
| KPI_DISCOVERY.md | KPI discovery design |
| WIDGET_INSERTION_REPORT.md | Widget insertion mechanics |
| SMART_RECOMMENDATION_PANEL.md | AI Studio recommendation panel design |
| SMART_PANEL_REGRESSION_REPORT.md | Regression pass on the recommendation panel |
| UX_FLOW.md | UX flow for the recommendation panel |
| CLICK_ACTIONS.md | Recommendation-panel click-action spec |
| UX_VALIDATION.md | UX validation pass |

**Historical purpose:** this sprint surfaced (but did not itself fix) that insert-kpi/insert-chart already 400'd on every semantic/studio-session dashboard — see group 23.

## 23. KPI Picker Integration Fix — archived 2026-07-22

| Document | Description |
|---|---|
| KPI_PICKER_TRACE.md | Traced why the picker reported "0 KPIs" while the dashboard rendered fine — picker's only source was the volatile in-memory `_SEM_DASHBOARDS` cache, never the dashboard's own persisted schema |
| KPI_PICKER_REGRESSION_REPORT.md | Regression pass after the fix |
| KPI_PICKER_GO_NO_GO.md | GO/NO-GO for the fix |
| CANONICAL_KPI_REGISTRY.md | The canonical, schema-derived KPI baseline the fix introduced |

**Status: RESOLVED**, not a future item — see `PROJECT_HANDOVER.md` §"KPI Picker Integration" for the current, corrected state (fixed same session as this cleanup).

## 24. Earlier root-cause / governance audits — archived 2026-07-22

| Document | Description |
|---|---|
| ROOT_CAUSE_ANALYSIS.md | Early root-cause analysis pass |
| MINIMUM_FIX_RECOMMENDATIONS.md | Minimum-fix recommendations from that pass |
| REPAIR_PRIORITY.md | Repair priority ordering |
| MODULE_OWNERSHIP.md | Module ownership map |
| INTEGRATION_REPORT.md | Integration report |
| REGRESSION_HISTORY.md | Regression history log |
| REGRESSION_REPORT.md | Regression report |
| HEADLINE_FAILURE_CLUSTERING.md | Headline failure clustering |
| HEADLINE_ROOT_CAUSE_REPORT.md | Headline-level root cause |
| HEADLINE_SCORE_BREAKDOWN.md | Headline scoring breakdown |
| PIPELINE_TRACE.md | General pipeline trace |

## 25. Phase A — Production Hardening — archived 2026-07-22

| Document | Description |
|---|---|
| PHASEA_IMPLEMENTATION.md | Fixed `EKL_NARRATIVE_ADAPTER` contextmanager; added healthchecks, prod compose, CI gate, benchmark provenance |
| PHASEA_REGRESSION_REPORT.md | Regression report for the above |

## 26. RC1 / v1.0.0 Release Stabilization — archived 2026-07-22

| Document | Description |
|---|---|
| RC1_RELEASE_REPORT.md | RC1 narrative — fixed D-01/D-02; QA avg 88.1% → 91.1% |
| RELEASE_CHECKLIST.md | Fully-checked RC1 release checklist (scope-frozen, 2 bounded fixes only) |
| GO_NO_GO_DECISION.md | Final GO/NO-GO for the v1.0.0 tag |

## 27. Platform Certification & Readiness — archived 2026-07-22

| Document | Description |
|---|---|
| ARCHITECTURE_CERTIFICATION.md | Architecture certification pass |
| EXECUTIVE_PLATFORM_CERTIFICATION.md | Read-only 14-domain certification, GO with conditions, Overall grade B |
| PRODUCTION_READINESS.md | Production readiness assessment |
| PRODUCTION_HARDENING_REPORT.md | Production hardening summary |
| FINAL_BENCHMARK.md | Final platform benchmark |
| BENCHMARK_REPORT.md | Benchmark report |
| BENCHMARK_REPRODUCIBILITY.md | Benchmark reproducibility check |

## 28. Version 1.1 — Knowledge Authoring & Resolution — archived 2026-07-22

| Document | Description |
|---|---|
| VERSION_1_1_KNOWLEDGE_REPORT.md | Master report — fixed KPI alias-blindness, 86 KPIs brought to 100% pack coverage |
| KNOWLEDGE_PACK_AUDIT.md | Task 1 — knowledge pack audit |
| COLUMN_RESOLUTION_REPORT.md | Task 2 — column resolution report |
| ALIAS_COVERAGE_REPORT.md | Task 3 — alias coverage report |
| EXPECTED_RANGE_COMPLETION.md | Task 4 — expected-range completion |
| DOMAIN_DATASET_REPORT.md | Task 5 — domain/dataset report |

## 29. Version 1.2 — Business Analytics Refinement — archived 2026-07-22

| Document | Description |
|---|---|
| BUSINESS_ANALYTICS_REFINEMENT_REPORT.md | Master report — 5 live bugs found via actual Studio use + 6 QA checks |
| VERSION_1_2_REPORT.md | Version summary |
| RECOMMENDATION_INTELLIGENCE_REPORT.md | Task 2 — recommendation intelligence |
| FORECAST_EXPLAINABILITY_REPORT.md | Task 3 — forecast explainability |
| PROMPT_ALIGNMENT_REPORT.md | Task 5 — prompt alignment |
| EXECUTIVE_LANGUAGE_GUIDE.md | Task 7 — executive language guide |

## 30. Version 2.0 — Executive Intelligence Refactor — archived 2026-07-22

| Document | Description |
|---|---|
| EXECUTIVE_INTELLIGENCE_V2_REPORT.md | Master summary — fixed Payroll/Record-Count-as-headline via metric-intelligence tier bias |
| ANALYTICS_ENGINE_AUDIT.md | Engine-level audit |
| BUSINESS_CAUSALITY_AUDIT.md | Task 3 — business causality audit |
| DRIVER_REASONING_REPORT.md | Tasks 3/4/5 — driver reasoning |
| EXECUTIVE_KPI_SELECTION_AUDIT.md | Tasks 1/2 — KPI selection audit |
| DOMAIN_ANALYTICS_QUALITY_REPORT.md | Task 11 — quality validation across all domains |
| PERCENTAGE_VALIDATION_REPORT.md | Task 10 — percentage validation |
| FORECAST_INTELLIGENCE_REPORT.md | Task 9 — forecast intelligence |
| EXECUTIVE_SUMMARY_REPORT.md | Tasks 7/8 — executive summary |

---

*When a new phase/sprint report is written in future, archive it here and add one row (or a new
group) above — the same discipline `DOCUMENT_INDEX.md` already asks for at the root level.*
