# Regression History

Compares Current (this certification, live-measured today) against the three prior milestones this
session produced, each cited from its own published report — not re-derived from memory.

## Money Bias

| | Baseline (pre-integration) | Production Integration | RFC-001 | RFC-003 | **Current** |
|---|---|---|---|---|---|
| Money Bias | 64.3% (9/14) | 64.3% (9/14) | unchanged (not in scope) | unchanged (not in scope) | **64.3% (9/14)** |

**Flat across every milestone, including today.** Consistent with the fact that no mission this
session — Production Integration, RFC-001, RFC-002, RFC-003, or this certification — has touched
`dash.headline` or `dash.kpis` selection logic. This is the one metric in this report that survived
the verbosity-methodology change (`FINAL_BENCHMARK.md`) unaffected, which is itself weak evidence
(not proof) that Money Bias specifically may be less verbosity-sensitive than Headline Accuracy.

## Headline Accuracy

| | Baseline | Production Integration | **Current** |
|---|---|---|---|
| Headline Accuracy (Excellent+Good / 14) | 28.6% (4/14) | 28.6% (4/14) | **71.4% (10/14), at `detailed` verbosity — not directly comparable** |

**Not claimed as an improvement.** `FINAL_BENCHMARK.md` documents in detail why this number cannot
be cleanly attributed to any RFC this session shipped: it was measured at a different verbosity
level than the historical baseline, and no mission between Production Integration and today modified
headline-selection or KPI-tile logic in a way that would predict a 43-point swing. The honest
conclusion is "unmeasured under comparable conditions," not "improved."

## Objective Alignment

| | Baseline | Production Integration | **Current (5-domain computable subset, same convention)** |
|---|---|---|---|
| Objective Alignment (avg, n=5 computable domains) | 51.0 | 55.0 | **38.0** |

Computed today from this certification's own per-domain `objective_alignment` dimension scores,
filtered to the same 5 domains (marketing, crm, finance, hr, manufacturing) `BENCHMARK_REPORT.md`
used, for a same-convention comparison. The result is *lower* than Production Integration's
figure. Per the same verbosity caveat above, this is **not confirmed as a regression** — it is
equally consistent with a verbosity confound (detailed dashboards' headline/summary text differs
from medium's, and this evaluator scores against exactly that text) as with a real decline. **This
is reported as an open finding requiring a controlled, medium-verbosity re-measurement, not resolved
by this certification.**

## Decision Layer Coherence / Evidence Ownership

| | RFC-001 (post) | RFC-002 (audit, no change) | RFC-003 (post) | **Current** |
|---|---|---|---|---|
| forecastOutlook.metric coherence | 100% (8/8 evaluable) | unchanged | unchanged | **100% (8/8 evaluable)** |
| Holistic decisionLayer coherence | 69.2%→75.0% (RFC-001's own framing) | 71.4% (10/14, this session's consistent re-derivation) | **100% (14/14)** | **100% (14/14)** |
| Driver/Risk/Recommendation ownership | 66.7% each (unfixed by RFC-001, by design) | 66.7% each (audited, not fixed) | **100% each** | **100% each** |

**A clean, confirmed, stable improvement** — the RFC-001→RFC-003 trajectory is real, was measured
live at every step (never merely projected past RFC-002), and holds up unchanged when re-measured
today, independent of the verbosity question above (decision layer / evidence ownership scoring
reads `bundle.drivers`/`risks`/`recommendations_v2`/`figures`, not KPI tiles or headline/summary
text, so it is not exposed to the same confound).

## Executive QA

| | RFC-001 | RFC-003 | **Current (all 14 domains)** |
|---|---|---|---|
| Scope | 3-domain spot-check, all pass | 6-domain spot-check, all pass, no errors | **14/14 domains, 1,098/1,124 verdicts passed (97.7%)** |

No prior mission ran QA across the full 14-domain set — this certification is the first full sweep.
97.7% is a new baseline, not a delta against a prior full-platform number (none existed before now).

## Business Plausibility

| | RFC-003 (4 affected domains) | **Current (all 14 domains)** |
|---|---|---|
| Confidence score range | 80–90 | **80–100, avg 91.4** |

Consistent with RFC-003's spot-check; the full-platform sweep confirms no domain outside RFC-003's
4-domain check produces a degenerate or crashing result either.

## New findings this certification surfaced, with no prior baseline to regress against

- **`EKL_NARRATIVE_ADAPTER` cross-process contamination** (`ARCHITECTURE_CERTIFICATION.md`) — not
  previously discovered because no prior mission's methodology interleaved QA and generation calls
  in one process. Not a regression (nothing "used to work" that broke) — a latent defect this
  certification's own methodology stress-test surfaced for the first time.
- **PACKAGE action's hardcoded `detailed` verbosity, unable to be overridden by the caller** — same
  category: newly discovered, not a regression, but it invalidates a chain of implicit assumptions
  (`FINAL_BENCHMARK.md`) about number-for-number comparability this whole session's benchmark
  reports carried forward without stating explicitly until now.
- **HR's missing Executive Summary** — a live, first-observation gap; no prior report checked
  Executive Summary presence across all 14 domains specifically.
- **F005 (forecast generic, 9/14) and F014 (contribution exceeds logical bounds, 9/14)** — the two
  largest systemic issues on the platform today, per `FINAL_BENCHMARK.md`'s systemic issues table.
  Neither was investigated or fixed by any mission this session; both are newly quantified here.

## Zero confirmed regressions

Across every metric this session has a valid, non-confounded prior baseline for (Money Bias,
Decision Layer coherence, evidence ownership, cross-surface consistency, the full backend pytest
suite — 1,716 tests, same 4 pre-existing Northwind/asyncio failures every mission has reported, 0
new, reconfirmed today), **nothing regressed.** The two figures that moved in a concerning or
ambiguous direction (Headline Accuracy's un-attributable jump, Objective Alignment's un-attributable
drop) are both explained by an uncontrolled methodology variable discovered during this
certification, not attributed to any specific RFC's work, and explicitly flagged as unresolved
rather than either dismissed or blamed on a specific prior mission.
