# Decision Templates Report — Phase 69, Module 8

## The template

Every EBRE recommendation follows the mission's own chain literally:

```
Problem -> Root Cause -> Business Lever -> Action -> Expected Outcome
```

`executive_business_reasoning/recommendation_engine.py` does NOT generate this from scratch — it
ENRICHES the same forecast-aware `Recommendation` objects `recommendation_engine` (Phase 29B.3)
already computes (title/action/rationale/expected_impact — all evidence-backed, all forecast-aware
already):

| Template field | Source |
|---|---|
| Problem | the existing `Recommendation.title` (already evidence-backed, e.g. "Reduce attrition") |
| Root Cause | the existing `Recommendation.rationale` (already cites driver/risk magnitude AND forecast outlook — not re-derived) |
| Business Lever | **new this phase** — the highest-importance authored PARENT of the target metric (Module 4's causal graph) — a real, controllable variable, not the (often lagging, uncontrollable) target metric itself |
| Action | the existing `Recommendation.action` |
| Expected Outcome | the existing `Recommendation.expected_impact`, or an honest fallback ("Outcome tracked against the cited forecast scenario.") when the source recommendation didn't supply one |
| Validation Metric | **new this phase** — the target concept's own authored display name, always populated when the metric resolves |

## Worked example (live, HR pack)

Input `Recommendation`: title="Reduce attrition", action="Launch a targeted retention plan for
IT", rationale="Attrition rose 15%, engagement fell 8%.", metric="employee_attrition_rate".

EBRE output:
- **Problem**: Reduce attrition
- **Root Cause**: Attrition rose 15%, engagement fell 8%.
- **Business Lever**: Increase Employee Engagement Score *(the highest-importance authored parent
  of Attrition Rate — Employee Engagement Score 0.8 importance beats Overtime Hours 0.55 and
  Employee Satisfaction 0.75)*
- **Action**: Launch a targeted retention plan for IT
- **Expected Outcome**: Attrition stabilizes within 2 quarters
- **Validation Metric**: Attrition Rate

Verified live via `test_recommendation_names_a_controllable_lever_not_the_target_metric` — the
business lever is never the target metric's own name.

## Why "Business Lever ≠ Target Metric" matters

The mission's own Module 12 (Executive Language) names "Reduce voluntary attrition" as a GOOD
domain-specific recommendation and "Build a growth engine" as a BAD generic one. The gap between
those two is not wording — it's whether the action names something leadership can actually pull.
"Reduce Attrition" restates the problem; "Increase Employee Engagement Score" (or "Improve
Onboarding," "Reduce Overtime Hours," whichever authored parent has the highest importance) names
the lever. This module's whole job is picking that lever from AUTHORED data, never from the target
metric's own name.

## What was not done

Hand-authored decision templates per domain (the mission lists this as a Knowledge Pack extension
item) — the ENRICHMENT approach above produces a real Problem→Root Cause→Lever→Action→Outcome
chain from existing authored+computed data without requiring 14 more packs to each author a
separate `decision_templates.json`; a literal authored-template file was judged redundant with
what this enrichment already produces, and risked drifting out of sync with the underlying
`Recommendation` objects it would otherwise duplicate.
