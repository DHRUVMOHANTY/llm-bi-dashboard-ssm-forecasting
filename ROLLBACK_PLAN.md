# Rollback Plan

This project is not a git repository (`git init` was never run), so there is no commit to revert.
Rollback here means undoing specific, enumerated file edits. Two levels are available depending on
how much of the integration needs to come out.

## Level 1 (recommended if rollback is ever needed): one-line kill switch

Every new code path in this sprint (`score_business_importance`'s evidence-sourced factors,
`hierarchy_preferred_headline`'s BUSINESS→OPERATIONAL widening) is gated on `evidence_coverage is
not None`. The ONLY call site in the entire codebase that supplies a non-`None` value is:

**`services/backend/studio_session/orchestrator.py`, lines 377-378:**

```python
ca.metric = _headline_from_ranking(ca.ranking, ca.bundle, adapter=adapter,
                                   evidence_coverage=ca.evidence_coverage) or "Revenue"
```

Reverting this single call to:

```python
ca.metric = _headline_from_ranking(ca.ranking, ca.bundle, adapter=adapter) or "Revenue"
```

restores byte-identical pre-integration behavior everywhere, with zero risk of missing a spot —
this was verified directly: this exact edit was made and reverted twice during this sprint's own
diagnostic work (`docs/archive/PRODUCTION_VS_SHADOW.md`), and both real 14-domain regenerations
behind `docs/archive/BENCHMARK_REPORT.md` used precisely this toggle to produce the "baseline"
pass. No other file needs to change for a full functional rollback.

**Verified current as of 2026-07-22:** `services/backend/studio_session/orchestrator.py` line 378
still contains exactly this call site, unchanged by anything completed this session (the KPI
Picker fix, forecast fallback, and documentation cleanup all touched different code paths).

## Level 2: full removal of the added code

If the added code itself should be deleted (not just disabled), revert these five files:

| File | What to undo |
|---|---|
| `services/backend/executive_metric_intelligence/importance.py` | Remove the `evidence_coverage` parameter and the `ev = evidence_coverage.by_metric.get(name)...` block; remove `driver_strength`/`recommendation_strength` weights and components; restore the original unconditional `bundle`-sourced `forecast_relevance`/`risk_contribution` logic |
| `services/backend/executive_metric_intelligence/headline.py` | Remove the `evidence_coverage` parameter; restore the PROTECTED branch to `(EXECUTIVE, BUSINESS)` only (drop `OPERATIONAL`); remove the `_CROSS_CLASS_MARGIN` constant and its branch in the cross-class check |
| `services/backend/studio_session/orchestrator.py` | Remove `evidence_coverage=None` from `_hierarchy_preferred_headline`/`_headline_from_ranking` signatures and their internal pass-through; Level-1 revert above already removes the only caller that supplies a real value |
| `services/backend/evidence_coverage/models.py` | Docstring-only change this sprint (no behavior) — reverting is optional, cosmetic |
| `services/backend/tests/test_executive_metric_intelligence_67a.py` | Remove the 5 new tests and the `reasons`-count assertion update (revert to `== 7`) — only needed if Level 2 code is also reverted, since the tests assert the new behavior |

## What rollback does NOT need to touch

`services/backend/shadow_ranking/` and `services/backend/evidence_coverage/engine.py` remain
exactly as they were before this sprint — this integration reused their logic by re-implementing
the validated formulas directly inside `executive_metric_intelligence` (per the mission's own
"reuse the exact weights, no recalibration" instruction), it did not import from either package.
Neither needs to change under any rollback level.

## Decision as of this sprint's close

Per this sprint's own measured findings (`docs/archive/BENCHMARK_REPORT.md`,
`docs/archive/PRODUCTION_VS_SHADOW.md`) — zero
regressions, one real measured gain (Manufacturing Objective Alignment +20), both deviations from
Shadow's prediction fully root-caused to pre-existing, unrelated causes (a safety guard and a
rendering-pipeline defect, neither introduced by this sprint) — **no rollback is recommended**. This
plan is kept on file for exactly the scenario it exists for: a future finding that changes that
conclusion.
