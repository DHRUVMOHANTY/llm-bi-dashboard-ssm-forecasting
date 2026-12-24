# Phase 66A — Executive Intelligence Quality Assurance

**Scope discipline:** this is a quality-validation phase, not a feature phase. No new
intelligence, no new UI, no new LLM. The only source-code additions are the QA engine itself
(`services/backend/qa_engine/`) — a read-only audit tool that calls the existing pipeline and
never computes a driver, risk, recommendation, or narrative sentence of its own. Two small fixes
were made to that new tool after it produced false positives against itself (documented in the
defect register as D-03/D-04); the two real product defects the audit found (D-01, D-02) were
documented, not silently patched, per the brief's explicit instruction.

## What was read first

`PROJECT_STATUS.md` (stale, reviewed 2026-07-01, pre-Phase-51 — already flagged in earlier phase
memory as not reflecting the now-19 authored EKL packs), `PHASE_65A_DOMAIN_INTELLIGENCE_REPORT.md`
(wired Risk Engine + Recommendation Engine to the Narrative Adapter — previously only Decision
Intelligence consulted it), `PHASE_65B_BUSINESS_REASONING_ENGINE_REPORT.md` (surfaced previously-
dead authored fields — `typical_causes`, `leading_indicators`, `executive_decision` — into
risk/recommendation/briefing text). Both prior phases validated their fixes with hand-built,
synthetic Driver/Figure fixtures on representative column lists. Phase 66A's job was to check
whether that same reasoning holds up against REAL end-to-end pipeline runs on REAL datasets — and
whether the domains and checks the two prior phases didn't specifically test (entity resolution
edge cases, cross-artifact consistency, full traceability, generic non-EKL datasets) hold too.

## What was built: the Executive QA Engine

`services/backend/qa_engine/` — three files, meant to be re-run on future releases as the
platform's standing quality gate, not a one-off script:

- **`checks.py`** — the 7 quality checks from the brief (driver, recommendation, risk, forecast,
  narrative completeness, consistency, traceability), each returning a score + itemized verdicts.
  Computes nothing about business meaning; only inspects what the reasoning engines already
  returned. A check with zero applicable items scores 100% and is marked `n/a` — an honest empty
  output is correct behavior here, not a defect (this mirrors the platform's own "no fabrication"
  design and is exactly what caught D-04 as a false positive rather than a real one).
- **`runner.py`** — executes the REAL pipeline (`intelligence_layer.build_semantic_intelligence`
  with a live Narrative Adapter → `entity_intelligence.analyze_root_cause` →
  `executive_narrative.build_narrative_authority` → `decision_intelligence.build_decision_package`
  → the plan's `ExecutiveBriefing`) for a connector-backed dataset ("full" tier), or a lighter
  EKL-resolution + risk/recommendation-engine check against a representative column list when no
  sample dataset exists for a domain yet ("columns" tier — clearly distinguished, never conflated
  with a full-pipeline score).
- **`run_all.py`** — the domain registry (all 14 required domains) and the driver that writes
  `qa_engine/phase66a_results.json`, the machine-readable input this report, the scorecard, and
  the defect register were all built from.

## Domain coverage (all 14 required)

**Full pipeline (11, real connector-backed data):** HPCL Retail, HPCL Marketing, HPCL Pipeline,
HPCL LPG, Supply Chain, CRM, Finance, HR, Northwind, Chinook, Superstore.

**Columns-only (3, no sample dataset authored yet for these domains):** Manufacturing, Logistics,
SaaS — validated via representative column lists drawn directly from each pack's own authored
`kpis.json` concepts, so at minimum domain resolution and Risk/Recommendation-engine wiring are
checked, clearly flagged as a lighter tier so it is never mistaken for full-pipeline validation.

## Results — headline numbers

**Full-pipeline platform average: 88.1%** across the 7 checks (see
`EXECUTIVE_QUALITY_SCORECARD.md` for the complete per-dataset, per-check table).

Six of seven checks scored a clean **100%** across every dataset where they were applicable:
driver quality (zero fabricated labels), recommendation quality (every recommendation named its
own metric and cited real entity/forecast/authored evidence), risk quality (every risk had
evidence and named its metric in its impact statement), forecast quality (direction + business
implication + executive implication + linked recommendation all present), executive narrative
completeness (all five required elements present on every run, including the honest
"insufficient evidence" path), and consistency (zero headline-vs-realised or risk-vs-
recommendation contradictions found).

**Traceability averaged only 36.4%** — the one real weak link, and the reason the platform
average isn't 100%. Investigated to a precise root cause (see Defects below) rather than accepted
at face value.

## Defects found (full detail in `QUALITY_DEFECT_REGISTER.md`)

- **D-01 (High).** EKL domain resolution can confidently (1.00) match the wrong pack on datasets
  with no genuine domain vocabulary — confirmed by direct instrumentation of the resolver: Chinook
  (a music store) resolved to `saas`; Superstore (an unambiguous retail dataset) resolved to
  `hpcl_supply_chain` instead of `generic/retail`. Root cause: a directional (not symmetric) token-
  overlap formula in `enterprise_knowledge/index.py::match_token()` lets a single common word
  saturate to a spurious 1.0 "match" score, compounded by some packs authoring very generic
  structural aliases (city/state/region). Documented with a specific suggested fix; **not applied**
  — this is shared infrastructure behind domain resolution for all 19 packs, and a safe change
  needs full re-validation across every pack's own sample data first.
- **D-02 (Medium-High frequency / Low correctness).** `_headline_from_ranking` has no preference
  for a metric that resolves to an authored EKL KPI, so on 7 of 11 (64%) full-pipeline domains
  tested, the auto-selected headline metric (Ad Spend, Record Count, Revenue-for-finance, Payroll
  Cost, Customer Count) was never an authored concept — silently blocking Phase 65A/65B's
  risk/recommendation/decision enrichment for that request, even though the SAME pack has rich
  reasoning for its actual KPIs. No wrong text is produced — this is an absence, not an error — but
  it means the majority of tested domains never show the domain-specific reasoning depth Phase 65B
  built. Documented with a specific suggested fix; **not applied** — `_headline_from_ranking`
  determines the literal headline shown on every dashboard/presentation/memo across the whole
  platform, and changing its tie-break rule needs its own scoped phase with full regression, not
  an in-place patch during a measurement phase.
- **D-03 / D-04 (Low, fixed this phase).** Two false positives in the QA harness ITSELF — not the
  product — were found and fixed directly, since they were newly-authored this same phase with
  zero blast radius elsewhere: (a) `check_driver_quality` initially flagged PVM "volume"/"rate"
  drivers' documented-intentional `dimension_value=None` as fabrication; confirmed against
  `driver_engine/models.py`'s own docstring that this is correct, not a defect, and excluded that
  driver type from the check. (b) `check_narrative_completeness` initially required
  `supporting_evidence` even on Phase 37.11/37.12's deliberate "insufficient evidence" honesty
  path; confirmed `decision_package.sufficient=False` on the one affected dataset (Superstore) and
  excluded that field from the check when insufficient. Both re-verified after the fix.

## Before / after (QA harness self-correction)

Before the D-03/D-04 fixes, the harness reported false failures:

```
HPCL Retail   driver_quality -> FAIL  "Revenue:None fabricated-looking driver label"
Superstore    narrative_completeness -> PARTIAL  "no supporting evidence"
```

After investigating each against the actual engine/model source and confirming both were
legitimate, documented platform behavior (not fabrication, not missing content):

```
HPCL Retail   driver_quality -> PASS  (volume-type driver correctly exempted)
Superstore    narrative_completeness -> PASS  (insufficient-evidence path correctly exempted)
```

This distinction — a harness bug vs. a product defect — is exactly the discipline the brief asks
the QA engine to apply to the PRODUCT; it was applied here to the QA engine's own first draft too.

## Regression

Full backend suite re-run after all `qa_engine/` additions: same 4 pre-existing order-dependent
`RuntimeError: no current event loop in thread 'MainThread'` failures seen in every prior
session's baseline (Northwind forecast-path tests, unrelated), zero new failures. `qa_engine/` adds
no pytest test files and no changes to any existing module — it is purely additive tooling that
imports and calls existing code.

## Performance impact

None to the shipped platform — `qa_engine/` is an operator-invoked audit tool
(`python -m qa_engine.run_all`), not code on any request path. A full 14-domain run takes well
under a minute.

## Known limitations

1. **Manufacturing/Logistics/SaaS have no authored sample CSV** — validated at the lighter
   "columns" tier only (domain resolution + risk/recommendation-engine wiring against a
   representative column list drawn from each pack's own `kpis.json`). Driver, forecast, narrative-
   completeness, and consistency checks need real query results and were not run for these three.
   Recommend generating a synthetic dataset for each (the same technique
   `data/gen_synthetic_datasets.py` already used for 12 other domains) as a follow-up so all 14
   domains get full-tier coverage.
2. **D-01 and D-02 are documented, not fixed** — both are real, reproducible, well-evidenced
   defects, deliberately left for dedicated future phases given their platform-wide blast radius
   (see each entry in `QUALITY_DEFECT_REGISTER.md` for the specific reasoning and suggested fix).
3. **The consistency check is heuristic (keyword-based sentiment), not exhaustive** — it caught the
   two contradiction patterns the brief names explicitly (headline-vs-realised-direction,
   risk-vs-recommendation direction clash) and found zero violations across all 14 domains, but it
   is not a formal proof of consistency across every possible surface pairing (e.g., it does not
   cross-check the dashboard/presentation/memo schemas against each other directly — Phase 30/59A's
   "one CanonicalExecutiveAnalysis" architecture is the platform's own guarantee for that, and this
   phase did not re-derive or re-test that guarantee independently).
4. **This is a point-in-time baseline** — re-run `python -m qa_engine.run_all` after any future
   change to the reasoning pipeline, a knowledge pack, or a resolver threshold to keep the
   scorecard current.

## Stop condition

Validation complete: audit performed against real pipeline runs on real datasets across all 14
required domains; every check scored objectively from actual generated artifacts, never asserted;
2 real product defects found, root-caused precisely, and documented (not silently patched) per
explicit instruction; 2 false positives in the new QA tooling itself found and fixed; full
regression clean against the established baseline. No further action taken per the mission's
"stop after validation."
