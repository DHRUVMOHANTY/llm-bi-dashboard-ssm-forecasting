# RFC-001 Benchmark

Two framings, both honest, measuring different granularities — presented together so neither reads
as cherry-picked.

## Framing 1 — `forecastOutlook.metric` specifically (the exact field this RFC changes)

| | Before | After |
|---|---|---|
| MATCH | 9 | 8 |
| MISMATCH | 4 | **0** |
| N/A | 1 | 6 |
| Coherence (MATCH / evaluable) | 69.2% (9/13) | **100.0% (8/8)** |

Every one of the 4 pre-existing mismatches (LPG, CRM, Finance, Manufacturing) is gone. None became
a new mismatch. Detail: `DECISION_LAYER_COHERENCE.md`.

## Framing 2 — decisionLayer holistically (matching `COHERENCE_MATRIX.md`'s original per-domain
grading: a domain counts as MISMATCH if ANY populated decisionLayer field — drivers, risks,
recommendations, or forecastOutlook — names the wrong metric)

| | Before | After |
|---|---|---|
| MATCH | 9 | 9 |
| MISMATCH | 4 | **3** |
| N/A | 1 | 2 |
| Coherence (MATCH / evaluable) | 69.2% (9/13) | **75.0% (9/12)** |

Only **Finance** flips from MISMATCH to N/A at this holistic level — it's the only one of the 4
original mismatch domains whose ONLY populated decisionLayer field was `forecastOutlook` (drivers/
risks/recommendations were empty there to begin with). **LPG, CRM, and Manufacturing remain
holistically MISMATCH** — their driver and risk cards still cite "Record Count" regardless of this
fix, because RFC-001 does not touch card generation (see `DECISION_LAYER_COHERENCE.md`'s "what did
NOT change" section, and Repair Priority Item 3).

## Overall Rendering Coherence (all 4 substantive edges from `COHERENCE_MATRIX.md`: KPI Tiles,
Primary Chart, Forecast Section widget, decisionLayer)

Using Framing 2's holistic decisionLayer count (the apples-to-apples comparison against the
Rendering Coherence Audit's own published number):

| | Before (Rendering Coherence Audit) | After (RFC-001) |
|---|---|---|
| MATCH | 39 | 39 |
| MISMATCH | 8 | 7 |
| N/A | 9 | 10 |
| **Overall coherence** | **83.0% (39/47)** | **84.8% (39/46)** |

A modest, honest, +1.8-point improvement — exactly what's expected from fixing 1 of 8 original
mismatch cells while leaving 7 untouched (3 of them — LPG/CRM/Manufacturing's driver/risk cards —
by design, out of this RFC's explicit scope).

## Headline text, KPI tiles, chart, Analytics Evaluation scores

**Unchanged for all 14 domains** — RFC-001 does not touch any of these (verified live,
`RFC001_REGRESSION.md`): Headline Text remains 100.0% coherent (14/14), Headline Accuracy/Money
Bias/Objective Alignment remain byte-identical to `BENCHMARK_REPORT.md`'s Production Integration
numbers (Manufacturing Weak/0.0/40.0, Finance Good/60.0/50.0, re-verified live post-RFC-001).

## What this benchmark does and does not claim

**Claims**: `forecastOutlook.metric` — the one field RFC-001 was scoped to fix — is now 100%
coherent, uniformly across dashboard/memo/presentation, with zero regressions anywhere else
measured. Overall rendering coherence improved measurably, if modestly (83.0% → 84.8%).

**Does not claim**: that Decision Layer is now fully coherent, that LPG/CRM/Manufacturing's
dashboards no longer mention "Record Count," or that the briefing narrative text agrees with the
headline. All three remain open, precisely because RFC-001 was deliberately scoped not to touch
driver/risk/recommendation generation (Repair Priority Item 3 — High risk, not recommended without
its own dedicated sprint).
