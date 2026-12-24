# Metric Classification Guide — Phase 67A

Implementation reference for `services/backend/executive_metric_intelligence/classifier.py`.

## What was found before writing any code

Direct inspection of 4+ knowledge packs' `ontology.json` (the concept files behind `kpis.json`)
before designing a single threshold:

| Pack | Concept | `importance` | `concept_role` | Ruleset 1/4 expectation |
|---|---|---|---|---|
| hr | Attrition Rate | 0.85 | retention | Executive |
| hr | Retention Rate | 0.85 | retention | Executive |
| hr | Employee Engagement Score | 0.80 | rating | Executive |
| hr | **Payroll Cost** | **0.65** | **cost** | **Operational** |
| hr | Training Hours / Completion | 0.60 | quantity/outcome | (brief says Executive — see gap note) |
| hr | Headcount (core/people, inherited) | 0.50 | quantity | (brief says Executive — see gap note) |
| core/finance | Revenue | 0.95 | revenue | Executive |
| core/finance | Cost | 0.85 | cost | (unclassified by brief) |
| hpcl_finance | Cash Flow | 0.80 | outcome | Executive |
| hpcl_finance | Operating/EBITDA Margin | 0.75 | margin | Executive |
| marketing | Customer Acquisition Cost | **0.85** | **cost** | **Executive** |
| marketing | Return On Ad Spend | 0.80 | outcome | Executive |
| marketing | Ad Spend | 0.70 | cost | (unclassified by brief) |
| hpcl_supply_chain | OTIF | 0.85 | outcome | Executive |
| hpcl_supply_chain | Order Fill Rate | 0.75 | outcome | Executive |
| hpcl_supply_chain | Inventory Level | 0.75 | inventory | Executive |
| hpcl_supply_chain | Demand Forecast Accuracy | 0.70 | outcome | (brief says Executive — see gap note) |

This single table is what determined the thresholds below — not the reverse. The two outliers
(Payroll Cost at 0.65 "cost", Customer Acquisition Cost at 0.85 "cost") are why `concept_role ==
"cost"` needed its own rule instead of one flat importance cutoff: a plain importance threshold
that classifies Payroll Cost Operational would also classify CAC Operational (both would sit below
any threshold high enough to keep Payroll Cost out), and a threshold low enough to let CAC through
would also promote Payroll Cost. The two only separate cleanly once cost-role metrics get their
own, higher bar.

## The algorithm

```
classify_metric(name, profile, adapter):
    if name matches a technical/data-quality pattern:          → TECHNICAL
    if name matches a structural row-count/id pattern
       or profile is a metric_intelligence vanity count:       → STRUCTURAL
    kpi, concept = authored_concept(name, adapter)
    if kpi and concept:
        if concept.concept_role == "cost":
            EXECUTIVE   if concept.importance >= 0.80
            OPERATIONAL otherwise
        else:
            EXECUTIVE   if concept.importance >= 0.75
            BUSINESS    if concept.importance >= 0.55
            OPERATIONAL otherwise
    elif kpi (authored but concept didn't resolve):             → BUSINESS (safe middle default)
    elif profile:
        EXECUTIVE  if profile.tier == 1   (no EKL — "business rules", Ruleset 2)
        BUSINESS   if profile.tier == 2
        OPERATIONAL otherwise
    else:                                                        → OPERATIONAL
```

## Threshold verification against the found-data table

| Threshold | Catches | Misses |
|---|---|---|
| Non-cost EXECUTIVE ≥ 0.75 | Attrition/Retention (0.85), Engagement (0.80), Cash Flow (0.80), Margin (0.75), OTIF/Fill Rate/Inventory (0.75-0.85), Revenue (0.95), ROAS (0.80) | Demand Forecast Accuracy (0.70) — falls to Business |
| Non-cost BUSINESS ≥ 0.55 | Training (0.60), Headcount (0.50 — *just* misses, falls Operational), most `outcome`/`utilization`-role mid-tier KPIs | — |
| Cost EXECUTIVE ≥ 0.80 | Customer Acquisition Cost (0.85) | — |
| Cost OPERATIONAL < 0.80 | Payroll Cost (0.65), Ad Spend (0.70), Cost Per Hire (0.70), Opex/Capex/Carrying Cost/Transportation Cost (0.65-0.70) | — |

## Documented gaps (content-authoring, not classification-logic defects)

Same discipline as Phase 66B's `DOMAIN_CONSTRAINTS.md` (which found 6 packs with zero
`expected_range` authoring and documented it as a v1.1 content gap rather than a code defect):

- **Training** and **Demand Forecast Accuracy** are named as Executive in the brief's illustrative
  Ruleset 4 list but are currently authored at 0.60-0.70 importance — one tier short of this
  phase's Executive threshold. A threshold change to force these two examples through would also
  pull in many other mid-importance concepts platform-wide (Cost Per Lead, Opex Efficiency,
  Dispatch Accuracy…), diluting what "Executive" means. Recommend re-authoring these two concepts'
  `importance` in a future content pass if the platform wants them literally at Executive tier.
- **Headcount** is authored at only 0.50 importance in `core/people` (the domain-neutral base
  concept every pack inherits, importance 0.50) — HR's own `ontology.json` does not re-author a
  higher importance for it. The brief's example expects Executive. Recommend either a per-pack
  override in `hr/ontology.json` (mirroring how HR already overrides other inherited concepts) or
  raising the shared base value if Headcount should rank higher across every domain that inherits
  `core/people`. Not changed this phase — a content-authoring decision, not a code change.

## Why the headline gate needed to be stronger than RC1's tie-break

RC1's D-02 fix (`_ekl_preferred_headline`) only intervenes when the leading candidates are within
15% of each other's statistical score. Phase 66B's live validation found "Record Count" winning
the headline OUTRIGHT — no tie at all — on 6 of 11 domains, because metric_intelligence's own
Phase 42 FIX 5 deliberately keeps a fact-grain Record Count (`aggregation COUNT`, not
`COUNT_DISTINCT`) a "legitimate activity count" at tier 2, score ~66-68, and several domains simply
have no tier-1 currency/derived-strategic measure to out-rank it. A tie-margin-based fix cannot
close this gap by construction — it only ever compares candidates that are ALREADY close. Ruleset
1's own wording ("must never... if a Business or Executive KPI EXISTS") is an existence check, not
a proximity check, so `executive_metric_intelligence.headline.hierarchy_preferred_headline()` scans
the FULL ranking, not just the near-tied subset, and is layered upstream of (and independent from)
the existing tie-break, which still runs unmodified for its own narrower case.

## Extending this classifier

- **New technical/structural name patterns** — add tokens to `_TECHNICAL_TOKENS`/
  `_STRUCTURAL_TOKENS` in `classifier.py`. Keep the match bar as strict as the existing tokens
  (whole-word, via `_name_has`) — a looser match risks misclassifying a legitimately-named business
  metric that happens to share a substring.
- **New cost-role elite threshold exceptions** — do not add a per-metric special case; if a
  pack's own authored `importance` for a cost-role concept crosses `_COST_EXEC_IMPORTANCE` (0.80),
  it already reaches Executive automatically. Adjust the concept's authored importance in its
  pack's `ontology.json` instead of the code.
- **A genuine user-metric-override path** — when Studio gains explicit metric selection, wire it
  as a new priority-0 check at the top of `classify_metric()` (Ruleset 2's third promotion route),
  ahead of the technical/structural checks — an explicit user request should still never be
  silently reclassified away from what they asked for.
