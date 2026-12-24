# Business Objective Coverage Report

## Before → After

| | Before | After |
|---|---|---|
| Overall | 0/179 (0.0%) | 0/179 (0.0%) — deliberately unchanged |

## Investigation (Step 5)

`executive_business_reasoning.objective_engine.executive_objectives(adapter)` → `pack_for(adapter)`
→ requires `adapter.is_available`, which requires `EKL_NARRATIVE_ADAPTER` to be truthy in the
environment. Verified live in the running `aibi_backend` container:

```
os.environ.get("EKL_NARRATIVE_ADAPTER") -> None
```

This is a **configuration issue**, not an adapter bug, not a knowledge issue, and not a pipeline
issue — the classification the mission's Step 5 asks for:

- **Not a knowledge issue**: `_derive_objectives` (the no-authoring fallback) works from a small,
  domain-general `concept_role → objective label` table already present for every domain's pack;
  it doesn't require per-domain authoring, only a resolved pack.
- **Not a pipeline issue**: `objective_engine.executive_objectives` is called correctly wherever
  `ca.reasoning` is built; the function returns `[]` exactly as designed when its one precondition
  (an available adapter) isn't met.
- **Is a configuration issue, and objectively an intentional one**: `enterprise_knowledge.context.
  narrative_adapter.adapter_enabled()`'s own docstring: "Off unless `EKL_NARRATIVE_ADAPTER` is
  explicitly truthy — so with no configuration the narrative path is untouched (byte-identical)."
  A deliberate staged-rollout gate, confirmed further by `qa_engine/runner.py` explicitly setting
  `EKL_NARRATIVE_ADAPTER=true` for its OWN benchmark runs (lines 48, 180) — i.e., the platform's
  own QA harness already relies on flipping this flag; it is a known, working lever, just not the
  live app's default.

## Why this sprint did not repair it ("only repair if objectively correct")

`executive_metric_intelligence.classifier.classify_metric` — the function headline ranking is
built on — ALSO calls `find_authored_kpi(name, adapter)`, gated on the identical
`EKL_NARRATIVE_ADAPTER` flag. Flipping the flag globally would change which candidates resolve to
an authored KPI, which changes `MetricClass` assignment for some candidates, which changes
`hierarchy_preferred_headline`'s eligibility sets — i.e., it would almost certainly change some of
the 14 domains' headline selections. This sprint's own explicit, hard success target is "Ranking
behaviour UNCHANGED." Enabling the adapter is therefore **not a safe repair within this sprint's
constraints**, regardless of how simple the flag flip itself is.

This is left at 0% deliberately, with the exact mechanism and a proven-working precedent
documented, for whichever future sprint owns evaluating the ranking-side impact of enabling EKL
enrichment platform-wide (explicitly the "future headline optimization sprint" this mission's own
closing line anticipates).
