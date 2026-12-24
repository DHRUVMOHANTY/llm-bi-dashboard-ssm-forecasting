# Decision Layer Coherence

Before/after comparison, all 14 canonical domains, real full-package generation (dashboard + memo +
presentation via `apply_message(session, "build the full package on the key business story")`) —
not simulated. "Before" figures are the Rendering Coherence Audit's own measured baseline
(`COHERENCE_MATRIX.md`); "after" figures are freshly measured post-RFC-001.

## forecastOutlook.metric vs ca.metric — the one field this RFC touches

| Domain | ca.metric | Before | After | Surfaces checked |
|---|---|---|---|---|
| retail | Revenue | MATCH | MATCH (unchanged) | dashboard, memo, presentation — identical |
| marketing | Ad Spend | MATCH | MATCH (unchanged) | dashboard, memo, presentation — identical |
| pipeline | Maintenance Cost | MATCH | MATCH (unchanged) | dashboard, memo, presentation — identical |
| lpg | Dispatch Volume | **MISMATCH** (Record Count) | **N/A** (correctly abstains — see below) | dashboard, memo, presentation — identical |
| supply_chain | Carrying Cost | MATCH | MATCH (unchanged) | dashboard, memo, presentation — identical |
| crm | Customer Lifetime Value | **MISMATCH** (Record Count) | **N/A** | dashboard, memo, presentation — identical |
| finance | Revenue Growth | **MISMATCH** (Revenue) | **N/A** | dashboard, memo, presentation — identical |
| hr | Payroll Cost | N/A (nothing rendered) | N/A (unchanged) | — |
| northwind | Revenue | MATCH | MATCH (unchanged) | dashboard, memo, presentation — identical |
| chinook | Customer Count | MATCH | MATCH (unchanged) | dashboard, memo, presentation — identical |
| superstore | Sales | N/A (no outlook rendered) | N/A (unchanged) | — |
| manufacturing | Wip Inventory Turns | **MISMATCH** (Record Count) | **N/A** | dashboard, memo, presentation — identical |
| logistics | Freight Spend | MATCH | MATCH (unchanged) | dashboard, memo, presentation — identical |
| saas | Mrr | MATCH | MATCH (unchanged) | dashboard, memo, presentation — identical |

**forecastOutlook coherence: 9/13 evaluable (69.2%) → 8/8 evaluable (100.0%), zero mismatches.**
Every domain that changed did so in the same direction: **MISMATCH → N/A, not MISMATCH → MATCH.**

## Why MISMATCH became N/A, not MATCH — verified, not assumed

`decision_layer.engine._forecast_outlook(metric, figures, forecasts)` returns `None` when
`figures.get(metric)` has no `forecast_growth` value — an existing, deliberate "never fabricate"
rule (the module's own docstring: "the honest empty-state rules are enforced here so no surface
fabricates content"). LPG, CRM, Finance, and Manufacturing's TRUE headline metrics (`Dispatch
Volume`, `Customer Lifetime Value`, `Revenue Growth`, `Wip Inventory Turns`) never had a real
forecast computed for them at all — confirmed in the Rendering Coherence Audit
(`ROOT_CAUSE_ANALYSIS.md`: their forecast candidate pools resolved to `Record Count` or `Revenue`
instead, a separate, still-open architectural gap — Repair Priority Item 2, not this RFC).

So RFC-001 correctly stops these 4 domains from showing a **wrong metric's forecast mislabeled as
the headline's own** — previously, Manufacturing's `forecastOutlook.metric` said "Record Count"
while the headline said "Wip Inventory Turns" (an outright contradiction an executive would notice).
Now it shows nothing rather than something false. That is a real, unambiguous coherence
improvement — the artifact no longer contradicts itself — but it is not the same claim as "the
correct forecast now displays." No forecast for the correct metric exists yet to display.

## What did NOT change (verified live, not assumed)

**Driver, risk, and recommendation card `metric` fields are unchanged** — still "Record Count" for
LPG/CRM/Manufacturing, confirmed live post-RFC-001:

```
manufacturing dash.driver_metrics: ['Record Count', 'Record Count', 'Record Count', 'Record Count']
manufacturing dash.risk_metrics:   ['Record Count']
```

**The briefing narrative text is unchanged for domains with real driver cards** — Manufacturing's
`decisionLayer.briefing.summary`, both before and after this RFC:

> "Record Count is growing, with clear contributing drivers. Record Count growth is concentrated —
> Night alone drove 333% of the change MoM. A slowdown in Night would materially reduce Record
> Count over the next 12 months, since it accounts for 333% of the growth."

— while the headline reads "Wip Inventory Turns Has Plateaued." This is exactly the scope boundary
documented in `RFC001_IMPLEMENTATION_REPORT.md`: `_situation_line` (which seeds the briefing) reads
the top driver's own `metric` field first and only falls back to the `metric` override when no
driver exists. **A real, remaining incoherence — correctly out of RFC-001's scope, belongs to
Repair Priority Item 3** (re-anchoring driver/risk/recommendation generation itself to `ca.metric`,
rated High risk/complexity in `REPAIR_PRIORITY.md`, not attempted here).

## Cross-surface consistency (dashboard / memo / presentation)

Verified live for all 14 domains via the full-package prompt: `forecastOutlook.metric` is
byte-identical across dashboard, memo, and presentation for every domain, both before and after
this RFC (they share the same `decision_layer_block(bundle, ...)` call on the same `bundle`
object) — this RFC's fix, and the residual gap above, apply uniformly to all three surfaces at
once, exactly as the Repair Priority document predicted.

## Bottom line

RFC-001 delivers precisely what it was scoped to deliver: `forecastOutlook.metric` coherence goes
from 69.2% to 100.0% (of evaluable cases) by replacing 4 false statements with 4 honest omissions,
uniformly across all three rendered surfaces, with zero regressions. It does not touch — and was
explicitly never meant to touch — the driver/risk/recommendation cards or the briefing narrative,
which remain anchored to the pre-`ca.metric` value for the same 3 domains (LPG, CRM, Manufacturing)
until a future, separately-scoped, higher-risk sprint addresses Repair Priority Item 3.
