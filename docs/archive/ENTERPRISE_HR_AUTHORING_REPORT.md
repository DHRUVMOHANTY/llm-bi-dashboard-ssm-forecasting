# Enterprise Human Resources — Enterprise Knowledge Authoring Report (Phase 53M)

**Pack:** `generic/hr` · **Version:** 1.0.0 · **Status:** approved → published → **LIVE**
**Date:** 2026-07-04 · **Type:** pure Enterprise Knowledge authoring (no runtime / EKL / parser / governance / StoryPlan / embedding-provider changes)

The third **non-HPCL, industry-neutral** pack in the layer (after `crm` and `marketing`). It teaches the platform **Human Resources & Workforce** intelligence — workforce analytics, recruitment, organisational structure, employee performance, attendance and leave, learning, succession, and workforce planning. It is designed to work for **every enterprise**, on any HCM (SAP SuccessFactors, Workday, Oracle HCM, PeopleSoft, Darwinbox, BambooHR).

---

## 1. Inheritance & Reuse (what was *not* re-authored)

Inherits **core modules only**:

`inherits: ["core/time", "core/geography", "core/finance", "core/people", "core/products"]`

**This pack reuses — and does not duplicate — the shared party and money concepts:**

| Reused concept | Source | Used for |
|---|---|---|
| `headcount` | core/people | **the Headcount KPI maps directly to the inherited concept — it is *not* re-authored** |
| `employee` | core/people | the individual the whole pack is about; `manager` *specialises* the person role without shadowing it |
| `revenue`, `cost` | core/finance | the business-performance end of the value spine and the parent of `payroll_cost` |
| `region`, `period` | core/geography, core/time | regional workforce roll-up and the reporting calendar |

**`headcount` is deliberately NOT authored** — `core/people.headcount` already owns it. The Headcount KPI (`kpis.json`) references `concept: "headcount"`, which resolves to the inherited core concept (verified: `headcount_is_own = false`, `source = core/people`). This is the same reuse discipline CRM used for `customer` and marketing used for `brand`. Likewise `employee` is reused as the person dimension; the HR `manager` role points at it rather than re-defining a person.

### Domain isolation — HR overlaps CRM, Finance, Asset Management and ESG
The brief's explicit constraints were "do not author generic employee aliases already owned by core/people" and "do not hijack CRM/Finance/Asset/ESG". Both were met **by construction** — HR never claims a surface another concept already owns:

- **CRM owns the customer retention/engagement surfaces**, so HR uses employee-scoped forms: `employee_attrition_rate`/`staff_attrition` (not bare `attrition_rate`/`attrition`), `employee_retention_rate` (not `retention_rate`), `employee_engagement_score`/`engagement_index` (not `engagement_score`/`engagement_rate`), `employee_satisfaction`/`esat` (not `csat`/`satisfaction_score`), and `recruitment_conversion_rate` (not `conversion_rate`).
- **core/finance owns `turnover` (as a revenue alias)**, so HR never uses bare `turnover` — only `employee_turnover_rate` / `staff_turnover`.
- **core/finance.cost_centre owns the `department` alias**, so HR's org unit is the concept `org_department` (aliases `dept` / `department_name` / `department_code`, never bare `department`), and its *display name* is "Org Department" so the name itself does not shadow the inherited alias (see §4).
- **core/people owns `employee` / `worker` / `staff member`**, so HR authors `manager`, `job_role`, `job_grade` etc. and never re-declares the generic person.
- **SaaS owns `seat`/`seats`**, so the HR `position` concept avoids `seat`.

---

## 2. Coverage

| Metric | Value |
|---|---|
| Own concepts | **39** (22 measures + 17 dimensions) |
| Effective concepts (incl. inherited) | 59 |
| Aliases (total) | **315** (density 5.3) |
| KPIs | **20** (full executive reasoning + data-quality per KPI) — *Headcount reuses inherited core/people* |
| Dimensions | 20 (17 own + employee + region + period) |
| Relationships | 39 (the full Recruitment → Hiring → Onboarding → Training → Performance → Promotion → Retention → Business Performance chain) |
| Business rules | 15 |
| Glossary terms | 17 |
| Synonyms (exact booster) | 14 |
| Business events | 10 |
| **Overall coverage** | **0.921** |

Extra advisory deliverables (loader-safe): **KPI Dependency Graph**, **Business Events**, **Future Data Mapping** (`data_mapping.json` — SuccessFactors / Workday / Oracle HCM / PeopleSoft / Darwinbox / BambooHR / Excel / Power BI field names per concept).

### KPI set (20)
Headcount *(reused core)* · Attrition Rate · Retention Rate · Employee Engagement Score · Employee Satisfaction · Time To Hire · Cost Per Hire · Training Hours · Training Completion · Performance Rating · Promotion Rate · Internal Mobility · Absenteeism Rate · Overtime Hours · Recruitment Conversion · Offer Acceptance Rate · Vacancy Rate · Productivity Index · Workforce Utilization · Learning Effectiveness.

### Dimensions (17 own)
business_unit · division · org_department · team · manager · job_role · job_grade · job_family · position · candidate · job_requisition · training_program · competency · performance_review · leave_type · employment_type · succession_plan.

---

## 3. Validation & Publishing

| Check | Result |
|---|---|
| Enterprise Validator — **errors** | **0** |
| Enterprise Validator — **warnings** | **0** |
| Published & gate-served | **yes** (verified live after backend restart) |
| Packs rejected | 0 |
| Business units after publish | **19** (was 18) |

Concept roles all fall inside the closed `ConceptRole` enum: `retention`, `rating`, `tenure`, `cost`, `quantity`, `outcome`, `performance`, `utilization`, `category`.

---

## 4. Embedding Improvements, Novel-Synonym Benchmark & the one warning fixed

**Novel-synonym probe: 130 HR surface forms** (SuccessFactors / Workday / Oracle HCM / PeopleSoft / Darwinbox / BambooHR plus common HR abbreviations TTH / CPH / eSat / eNPS / HiPo / FTE):

| Metric | Value |
|---|---|
| Recall | **130 / 130 = 1.00** |
| Role accuracy | **1.00** |
| Method | 100% exact-alias (deterministic) |

**The one warning, found and fixed.** The first validate raised a single warning: the `org_department` concept's **display name** "Department" normalised onto `core/finance.cost_centre`'s inherited `department` alias. The shadow check covers the concept *name*, not just its id and aliases (the id `org_department` and all aliases already avoided bare `department`). Fixed by renaming the display name to **"Org Department"**. → **0 warnings.** (Lesson logged: the inherited-alias shadow check normalises the concept **name** too, not only id/aliases.)

**False-positive analysis — honest.** Of 16 genuinely-foreign negatives, **14 were correctly left unresolved**. The two resolutions were both *embedding* fuzzy-matches on single bare foreign tokens (with a forced domain confidence of 1.0), not exact-alias matches, and both are **inert in the live pipeline**:
- `sell_through` → inherited `core/people.Customer` (0.79) — the shared-core artifact already documented in Phase 53L; `sell_through` only appears on a retail table where retail owns the exact alias.
- `purchase_requisition_no` → HR `Job Requisition` — a procurement token; it only appears on a procurement table where `hpcl_procurement` owns `purchase_requisition_no` exactly and the domain gate selects procurement.

**No HR concept produced an exact-alias false positive**, and neither fuzzy-match survives domain gating.

---

## 5. Cross-Domain Benchmark — zero hijack (incl. the live CRM & Marketing packs)

Every industry still detects **its own** domain, **byte-identical** to the pre-53M baseline:

| Industry | Domain detected | Conf | Δ vs baseline |
|---|---|---|---|
| Retail | retail | 1.00 | unchanged |
| Finance | finance (generic/finance) | 1.00 | unchanged |
| Manufacturing | manufacturing | 0.94 | unchanged |
| Logistics | logistics | 0.69 | unchanged |
| SaaS | saas | 0.74 | unchanged |
| Healthcare | healthcare | 0.80 | unchanged |
| Insurance | insurance | 0.68 | unchanged |
| Energy | hpcl_pipeline | 0.92 | unchanged |

- **`hr` wins zero** benchmark industries; **no benchmark flip** on any industry (`hr_wins = []`, `any_flip = {}`).
- **Healthcare protected.** Healthcare's schema carries a `department` column; because HR does **not** claim `department`, healthcare still resolves it to `core/finance.cost_centre` exactly as before (improvement stays 0) — HR does not perturb it.
- **The live-pack acid tests.** HR overlaps CRM most (both speak retention/engagement). The synthetic CRM schema still resolves to **`crm`, conf 1.0**, and the marketing schema still resolves to **`marketing`** — HR hijacks neither live pack.

**Positive detection (own domain):** a synthetic HR schema (`headcount, employee_attrition_rate, employee_retention_rate, employee_engagement_score, time_to_hire, cost_per_hire, training_completion_rate, vacancy_rate, absenteeism_rate, performance_rating` over tables `employees / hr_headcount / recruitment`) → **`hr`, confidence 1.0, 10/10 columns resolved** (including `headcount` resolving through the reused core concept).

---

## 6. Regression Suite

**Standing baseline held — only the 3 pre-existing failures remain** (`test_chinook_end_to_end_honest_narrative`, `test_sql_pandas_parity_of_forecast_series`, `test_northwind_forecast_coverage`, all unrelated to knowledge). Two `test_ekl_evaluation_49` assertions were updated: business-units `18 → 19`, and the "reference pack has highest coverage" test now also excludes `generic/hr` as a fully-authored peer (the same treatment `generic/hpcl_*`, `generic/crm` and `generic/marketing` already receive). All goldens byte-stable.

---

## 7. Honest Scope & Knowledge Gaps

- **No live HR dataset was loaded** — knowledge-layer readiness only; dashboard/deck/memo artifact quality is unmeasured for this domain.
- **Compensation depth is light.** `payroll_cost` links HR to finance, but pay-equity, compa-ratio, benefits and total-reward vocabulary are a future extension.
- **DEI / diversity metrics are intentionally out of scope** here — they belong with ESG's social pillar and a dedicated DEI extension, not a general workforce pack.
- **`department` resolves to finance, not HR.** Because the `department` alias is owned by `core/finance.cost_centre`, a bare `department` column attributes to finance; HR's richer org surfaces (`dept`, `org_department`, `business_unit`, `division`) carry the HR reading. A shared `core/org` module would let the org hierarchy be expressed once (see §8).
- **Advisory deliverables are advisory** — business events / DQ rules / dependency graph are stored, not yet consumed by a runtime engine.

---

## 8. Cross-Domain Integration & Future Extensions (documented, **not** implemented)

1. **A `core/org` module.** `business_unit`, `division`, `department` and `team` are a universal org spine that HR, finance (cost centre) and every operational pack re-express separately. A shared core would unify them and let `department` mean one thing across HR and finance.
2. **HR → Finance productivity spine.** `productivity_index` and `payroll_cost` connect workforce effectiveness to `revenue` and `cost`; once a shared finance-exec core exists, workforce-cost-to-value becomes a first-class cross-pack link.
3. **HR ↔ CRM/ESG people bridges.** HR's `employee` is the same party behind CRM's `sales_representative`/`support_agent` and ESG's safety-training population; a shared people core would let workforce, sales-capacity and safety analytics share one employee vocabulary.

All deferred by design — this is an authoring phase.

---

## 9. Files

`services/backend/knowledge/organizations/generic/hr/` — `ontology.json`, `kpis.json`, `dimensions.json`, `relationships.json`, `business_rules.json`, `synonyms.json`, `narratives.json` (+ business_events + kpi_dependency_graph), `glossary.json`, `_meta.json`, `data_mapping.json` (advisory).

**14 published packs now live:** the 11 HPCL packs (retail, terminal, pipeline, refinery, lpg, aviation, asset_mgmt, supply_chain, procurement, esg_hse, finance) **+ the three industry-neutral packs, `crm`, `marketing` and `hr`.**
