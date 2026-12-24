# Headline Difference Report

For every domain where the shadow headline differs from production, the exact evidence delta that
caused it — never "because the score increased." All values are real, captured from the live
`ShadowCandidateScore` breakdowns; "OLD" = production's real `score_business_importance` (narrow
`bundle.figures`/`bundle.risks`); "NEW" = the shadow score (`EvidenceCoverage`-sourced
`forecast_relevance`/`risk_contribution` + the 2 new factors).

## Finance: Revenue → Revenue Growth

| Candidate | Old evidence | New evidence | Score contribution | |
|---|---|---|---|---|
| Revenue (default) | forecast_relevance=15.0, risk=0, stat=8.0 → **23.0** | forecast=15.0, risk=0, stat=8.0, **+recommendation_strength=8.0** → **31.0** | +8.0 | |
| Revenue Growth (challenger) | forecast_relevance=7.5 (eligible, not computed), risk=0, stat=8.0 → **15.5** | forecast=**15.0** (now has a live forecast in EvidenceCoverage), risk=**12.0** (now has a cited risk), stat=8.0, **+driver_strength=8.0, +recommendation_strength=8.0** → **51.0** | +35.5 | |

**Headline change**: both candidates are BUSINESS class, so this is a same-class swap gated by the
15.0-point same-class margin (production's own existing `_SAME_CLASS_MARGIN` discipline). Old gap
(Revenue ahead by 23.0−15.5 = **7.5**, in the default's favor, no swap) → New gap (Revenue Growth
ahead by 51.0−31.0 = **20.0**) → clears the margin. Driven almost entirely by Revenue Growth
gaining a forecast it never had computed before (Evidence Coverage Sprint's expanded forecast
selection), plus a newly-computed risk and driver — none of which existed in the narrow, pre-
sprint evidence set at all.

## Manufacturing: Machine Availability → Wip Inventory Turns

| Candidate | Old evidence | New evidence | Score contribution | |
|---|---|---|---|---|
| Machine Availability (default, already Sprint-2-promoted) | no forecast, no risk, stat=2.4 → **2.4** | forecast=**15.0** (new), risk=0, stat=2.4 → **17.4** | +15.0 | |
| Wip Inventory Turns (challenger) | no forecast, no risk, stat=2.08 → **2.08** | forecast=**15.0**, risk=**12.0**, stat=2.08, **+driver_strength=8.0, +recommendation_strength=8.0** → **45.08** | +43.0 | |

**Headline change**: Old gap (both near-zero, Machine Availability marginally ahead by 0.32) →
New gap (Wip Inventory Turns ahead by 45.08−17.4 = **27.68**) → clears the same-class margin
(15.0). Driven by Wip Inventory Turns gaining ALL FOUR evidence types (forecast, risk, driver,
recommendation) while Machine Availability gained only a forecast — a direct consequence of the
Evidence Coverage Sprint's broader candidate reach finally producing risk/driver/recommendation
evidence for a candidate that never had any before.

**Caveat**: this domain's manual Executive Review verdict was UNCERTAIN (Machine Availability was
itself judged "reasonable but arbitrary among a ~10-way statistical tie"). Wip Inventory Turns is
an equally legitimate manufacturing KPI (lean-inventory efficiency) — this is a swap between two
plausible candidates, not a clear wrong→right correction. The evaluator's Weak→Excellent jump is
real (see below) but is largely explained by Wip Inventory Turns happening to ALSO resolve against
a rendered KPI tile where Machine Availability didn't (the pre-existing headline-vs-KPI-tile
disconnect) — a second, compounding effect alongside the genuine evidence-driven score change.

## Logistics: Freight Spend → Shipment Volume

| Candidate | Old evidence | New evidence | Score contribution | |
|---|---|---|---|---|
| Freight Spend (default) | forecast=15.0, risk=0, stat=8.0 → **23.0** | forecast=15.0, risk=0, stat=8.0, **+recommendation_strength=8.0** → **31.0** | +8.0 | |
| Shipment Volume (challenger) | forecast_relevance=7.5 (eligible, not computed), risk=0, stat=4.96 → **12.46** | forecast=**15.0** (new), risk=**12.0** (new), stat=4.96, **+driver_strength=8.0, +recommendation_strength=8.0** → **47.96** | +35.5 | |

**Headline change**: Old gap (Freight Spend ahead by 23.0−12.46 = **10.54**) → New gap (Shipment
Volume ahead by 47.96−31.0 = **16.96**) → clears the same-class margin (15.0). Same pattern as
Finance: the challenger gains a real forecast plus a newly-computed risk and driver it never had
before; the default gains only a recommendation.

## Common pattern across all 3 changes

In every case, the challenger's score jump combines a REAL forecast (`forecast_relevance`
7.5→15.0 or 0→15.0), a newly-computed risk (`risk_contribution` 0→12.0), and the two NEW factors
(`driver_strength`, `recommendation_strength`) — all four are direct products of the Evidence
Coverage Sprint's expanded candidate reach, not of any score-weight change (none were made — see
`shadow_ranking/engine.py`, which reuses production's exact 15/12/8/8-point weights).

**Checked directly, not assumed**: removing `driver_strength` + `recommendation_strength` from
both sides of each comparison and recomputing the gap shows the 15.0 margin would NOT have been
cleared in ANY of the 3 domains on forecast + risk alone:

| Domain | Full gap (all 4 factors) | Gap without driver+recommendation | Would still clear 15.0 margin? |
|---|---|---|---|
| Finance | 20.0 | 12.0 | **No** |
| Manufacturing | 27.68 | 11.68 | **No** |
| Logistics | 16.96 | 8.96 | **No** |

All four evidence types were load-bearing in every single change this sprint produced — this
sprint's two genuinely NEW factors (driver/recommendation strength, which did not exist as ranking
inputs before this experiment) were not decorative; without them, the shadow ranker would have
changed ZERO of the 14 domains.
