# RFC-003 Implementation Report

Implements the follow-on GO_NO_GO_ITEM3.md recommended: promote `evidence_coverage`'s already-computed,
correctly-anchored evidence onto the bundle once `ca.metric` is finalized. No new evidence is
generated, no pipeline step is reordered, no ranking/rendering/QA/evaluator logic is modified.

## What changed (2 files + 1 docstring + tests)

| File | Change |
|---|---|
| `evidence_coverage/engine.py` | New function `promote_evidence(bundle, evidence_coverage, metric) -> bool`. Looks up `evidence_coverage.by_metric[metric]`; if absent, no-op (returns `False`); if present, replaces `bundle.drivers`/`bundle.risks`/`bundle.recommendations_v2` with that entry's `drivers`/`risks`/`recommendations` (note the name: `MetricEvidence.recommendations`, not `recommendations_v2` — only the bundle field is named `_v2`). No other bundle field touched. `build_evidence_coverage` itself is untouched — this is a new, additive function, not a modification |
| `evidence_coverage/__init__.py` | Exports `promote_evidence` alongside the existing `build_evidence_coverage` |
| `evidence_coverage/models.py` | One docstring line updated on `EvidenceCoverage` — it was accurate to say "NOT read by any renderer"; now notes that `by_metric[ca.metric]` is promoted onto the bundle, so renderers read it indirectly, through fields they always read |
| `studio_session/orchestrator.py::_build_canonical_analysis` | One call site, immediately after `ca.metric = _headline_from_ranking(...)` and before Business Plausibility runs: `if ca.bundle is not None and ca.evidence_coverage is not None: promote_evidence(ca.bundle, ca.evidence_coverage, ca.metric)`, wrapped in the same non-fatal try/except pattern every other step in this function uses |

## Where the call site was placed, and why

Immediately after `ca.metric` but **before** Business Plausibility, EBRE, root-cause, narrative
authority, and decision package all run — every one of those steps reads `ca.bundle`. Placing the
promotion here means all of them see the corrected evidence too, not just the final rendered
`decisionLayer` block. This was a deliberate reading of the RFC's own STEP 1 ("After `ca.metric` has
been finalized, lookup...") — the step names one trigger condition (`ca.metric` finalized), not one
specific downstream consumer, so promoting as early as possible after that condition is met gives
every consumer the same, single, corrected view of the bundle — consistent with Phase 59A's
"one canonical analysis, shared by everything" design this whole codebase already follows.

## Compliance with the RFC's strict rules

Verified by re-reading the diff against each rule after implementation:

- **No reordering of `assemble_intelligence`** — untouched; `evidence_coverage` is computed exactly
  where it already was, by `intelligence_layer/__init__.py::build_semantic_intelligence`.
- **No modification to Executive Metric Hierarchy / Business Importance / ranking** —
  `executive_metric_intelligence/`, `_headline_from_ranking`, `metric_intelligence/` — none touched.
- **No modification to EvidenceCoverage computation** — `build_evidence_coverage`'s body is
  byte-for-byte unchanged; `promote_evidence` is a new, separate function appended after it.
- **No modification to Widget Planner / KPI Planner / forecasting algorithms / decision_layer / QA /
  analytics evaluators** — confirmed by `git diff`-equivalent review: the only files touched are
  listed above. `decision_layer/engine.py` (RFC-001's file) was not opened this time.

## Tests

6 new tests in `tests/test_evidence_coverage.py` (`TestPromoteEvidence`), all passing alongside the
11 pre-existing tests in that file (17/17):

- `test_replaces_drivers_risks_recommendations_when_entry_present` — the core behavior, and confirms
  no other bundle field is touched.
- `test_noop_when_metric_absent_from_by_metric` — Step 1's "if absent, perform no action."
- `test_noop_when_bundle_or_coverage_or_metric_missing` — defensive guards.
- `test_respects_materiality_empty_lists_stay_empty` — Step 3's "never fabricate."
- `test_byte_identical_when_metric_already_matches_lead` — Step 4's safety property, proven at the
  function boundary (promoting a copy of the bundle's own existing evidence changes nothing
  observable).

## Live verification (not just unit tests)

Full backend pytest suite run after implementation: same 4 pre-existing baseline Northwind/asyncio
failures every prior mission in this project has reported, 0 new. Detail: `RFC003_REGRESSION.md`.

All 14 canonical domains regenerated live via the same production entry point every prior mission
used (`create_session` + `apply_message("build the full package...")`). Detail and numbers:
`PROMOTED_EVIDENCE_REPORT.md` and `RFC003_BENCHMARK.md`.
