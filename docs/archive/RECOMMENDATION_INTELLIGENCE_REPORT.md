# Recommendation Intelligence Report — v1.2 (Task 2)

## The bug, found live in three places, not one

The mission's own example — "Never recommend 'Build a growth engine' for HR datasets" — was
tested directly: generate a Full Package for `hr_data` (a stagnant Payroll Cost metric,
`strategic_stagnation` archetype). The literal phrase appeared **three times**, in three
independent modules, not one:

| # | Location | What it said (HR, live) | Why it's wrong |
|---|---|---|---|
| 1 | `executive_narrative/narrative_authority.py::_decision_from()` | Leadership Decision: **"Build a new growth engine"** | Hardcoded for every `strategic_stagnation` verdict regardless of domain — SaaS/startup jargon on a Payroll Cost decision |
| 2 | `execution_intelligence/planner.py::_actions()` | Action plan lead action: **"Launch a growth-engine validation experiment"**, owner **Marketing** | Same hardcoded phrase in a second module; owner hardcoded to Marketing even though the decision has nothing to do with marketing |
| 3 | `execution_intelligence/monitoring.py::success_metrics()` | "Measured by: **New customer acquisition** → Payroll Cost growth" | Leading indicator hardcoded to "New customer acquisition" for every `strategic_stagnation` archetype |

Finding #3 is arguably the most damaging of the three: it isn't just off-brand vocabulary, it's a
**factually wrong measurement plan** — telling an HR leadership team to judge a payroll-cost
initiative's success by counting new customers.

## Fix — one domain signal, three consumers

New module `executive_narrative/domain_language.py`:
- `domain_from_adapter(adapter)` — the bare business-unit key (`"hr"`, not `"generic/hr"`) from
  the Narrative Adapter's resolved knowledge pack, when available.
- `stagnation_initiative(domain, metric)` — domain → keyword-matched phrase (e.g. HR + "payroll"
  → "Conduct a Compensation Review"; HR + "attrition"/"retention" → "Launch a Retention Program";
  HR + "hir"/"vacan" → "Launch a Recruitment Strategy"; HR + "train" → "Launch a Training
  Initiative") with a domain default, then a fully generic but still concrete fallback
  (`f"Launch a Targeted Improvement Initiative for {metric}"`) when the domain itself isn't
  recognised. Covers HR, Finance, Marketing, Supply Chain, Logistics, Manufacturing, CRM, SaaS,
  Retail per the mission's own domain/KPI lists.

**Consumer 1** (`narrative_authority.py`): `_decision_from()` now takes `adapter`/`metric` and
calls `stagnation_initiative()`. Because the EKL Narrative Adapter is gated by
`EKL_NARRATIVE_ADAPTER` (off by default in this environment) while `semantic_enrichment`'s own
domain detection (`EKL_INTEGRATION`, on by default) is what actually grounds the headline in
practice, `ground_narrative()` (`semantic_enrichment/narrative_ground.py`) ALSO re-derives
`decision.option_a` from its own domain signal whenever one is confidently known — so the fix
fires under the environment's actual default configuration, not only when the separate adapter
flag happens to be on.

**Consumer 2 + 3** (`execution_intelligence/planner.py` + `monitoring.py`): `build_execution_plan()`
gained an optional `domain` parameter, threaded to `_actions()` and `success_metrics()`. The
"validate" mode's lead action now: uses the named opportunity entity when one exists (phrased as
"Launch a validation experiment focused on {entity}" — never "acquisition"), else
`stagnation_initiative(domain, metric)`; its owner is resolved via the module's own pre-existing
`owner_for(text, archetype)` keyword rule (previously hardcoded to `MARKETING`, unused now).
`success_metrics()` gained a `_STAGNATION_LEADING` domain→leading-indicator map (HR → "New hires /
vacancy fill rate", Finance → "New revenue or margin initiatives launched", Manufacturing →
"Process / yield improvement initiatives launched", Marketing/CRM/SaaS/Retail correctly keep
"New customer acquisition" — it's genuinely right there). `studio_session/orchestrator.py` gained
`_resolve_domain_for_plan()`, the same dual-source (enrichment-first, adapter-fallback) domain
resolution as the narrative fix, wired into the Phase 39 execution-plan call site.

## Live result (HR, re-generated after the fix)

| Field | Before | After |
|---|---|---|
| Leadership Decision | "Build a new growth engine" | **"Conduct a Compensation Review"** |
| Action plan lead / owner | "Launch a growth-engine validation experiment" / Marketing | **"Conduct a Compensation Review"** / Strategy |
| Measured by (leading indicator) | "New customer acquisition → Payroll Cost growth" | **"New hires / vacancy fill rate → Payroll Cost growth"** |

Verified via screenshot (`hr_memo_v2.png`) and the live memo JSON.

## Traceability to at least one KPI

`qa_engine`'s pre-existing `check_recommendation_quality` already asserts a recommendation
mentions its own metric; the new `check_recommendation_domain` (Task 9) adds the domain-jargon
gate specifically (banning the literal "growth engine" phrase for any non-SaaS domain) and
re-confirms metric traceability. **Live: 12/14 domains pass (2 correctly `n/a` — Northwind/
Superstore built no recommendations this run); 0 failures, 0 jargon detections.**

## What was deliberately NOT done

- **A dedicated per-domain recommendation template library** beyond the `strategic_stagnation`
  phrase map — the mission's own example and every live-found bug were all on this ONE archetype's
  decision text; the other archetypes' decision text (`_decision_from`'s decline/growth branches)
  was checked and found to already read generically but non-jargon-specifically (e.g. "Act on the
  identified deterioration now") — no live bug found there, so none was manufactured.
- **A new "HR" owner type** in `execution_intelligence`'s fixed owner set — see
  `BUSINESS_ANALYTICS_REFINEMENT_REPORT.md`'s "What was deliberately NOT done."
