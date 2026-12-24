# Recommendation Pipeline Trace — Sprint 2, Work Item 2

Traced `recommendation.action` through the complete pipeline:
`recommendation_engine → decision_layer → governance → conformance → persist`.
No recommendation-generation logic was touched — the fix is confined to two prose-reconciliation
passes that ran downstream of generation.

## Trace method

Direct instrumentation (monkey-patching each stage's own function to print the `action` field of
every recommendation immediately before returning) during a live regeneration of the Manufacturing
dashboard, confirmed reproducible on Pipeline, CRM, Logistics.

| Stage | Function | `action` observed |
|---|---|---|
| 1. Generation | `recommendation_engine.build_recommendations()` | **Populated** — e.g. `"Build secondary Maintenance Cost drivers so the outlook does not rest on ATF."` |
| 2. Assembly | `decision_layer.engine.decision_layer_block()` (return value) | **Populated** — confirmed identical to stage 1, via a patched `_rec_card` |
| 3. Root-cause injection | `entity_intelligence.surface_adapter.scrub_schema()` (Phase 35.8/35.9, runs on the dashboard schema before governance) | **Emptied** ← |
| 4. Governance | `governance_gate.enforce_governance()` → `entity_intelligence.legacy_reconcile.reconcile_legacy()` | Would have ALSO emptied it independently (see below) |
| 5. Persist | `default_store.persist()` / `_save_dashboard()` | Empty (inherited from stage 3) |

## Root cause

Two independent schema-walking scrubbers, in two different modules, both recursively touch every
string field of every dict in the schema with no exclusion for a recommendation's `action` key:

1. `entity_intelligence/surface_adapter.py::scrub_schema()` — walks the WHOLE dashboard schema and
   removes any sentence containing a phrase in `BANNED_SUBSTRINGS`. That list includes the bare
   substrings `"build secondary"` and `"investigate what powered"` — authored (per its own
   docstring) against an OLDER legacy surface's own bare, unattributed remediation prose ("Build
   secondary drivers.", with no entity attribution) — but `recommendation_engine`'s real,
   evidence-cited action templates open with the identical words:
   - `"Build secondary {metric} drivers so the outlook does not rest on {anchor}."` (diversification)
   - `"Investigate what powered recent {metric} performance and reinforce the repeatable drivers before the trajectory cools further."` (mitigation)
2. `entity_intelligence/legacy_reconcile.py::_walk()` / `_TAUTOLOGY` — an independent, separately-
   defined regex with the SAME two bare substrings, run again inside the governance gate's
   conformance pass. Confirmed it would have emptied `action` a second time even if stage 3 hadn't
   already done so (both were patched; both matched).
3. `legacy_reconcile._ITEM_TEXT_KEYS` also included `"action"` in the text used to decide whether
   to drop a WHOLE recommendation card — after excluding `action` from the per-field scrub (fix #1),
   the raw, un-blanked action text on its own STILL matched `_TAUTOLOGY` in this combined check,
   causing the entire recommendation card to be silently dropped from the list instead of just its
   `action` field — confirmed live (manufacturing's `decisionLayer.recommendations` went from 2
   items-with-blank-action to 0 items until this second exclusion was also made).

Both `BANNED_SUBSTRINGS` (surface_adapter.py) and `_TAUTOLOGY` (legacy_reconcile.py) were authored
to catch a real, different failure mode — a self-referential "the metric moved because its own
volume moved" tautology and the generic, unattributed canned remedy that used to follow it. They
were never validated against `recommendation_engine`'s (a NEWER, Phase 29B.3 module) own,
independently-evidenced action text, which happens to open with the same words while citing a real
entity (`ATF`, `Western Europe`, `Plant-B`) every time — the OLD pattern this ban targets never
does.

**Confirms an already-established policy, previously honored inconsistently**: `studio_session/
orchestrator.py`'s own Phase 61A revoicing comment already says *"the leading action verb IS the
governed decision, so `action` is left untouched"* — that policy simply hadn't been extended to
these two earlier-running scrubbers.

## Fix (evaluator/prose-reconciliation code only — no recommendation-generation logic changed)

| File | Change |
|---|---|
| `entity_intelligence/surface_adapter.py::scrub_schema()` | Skip the `action` key in the per-field scrub loop |
| `entity_intelligence/legacy_reconcile.py::_walk()` | Skip the `action` key in the per-field neutralize loop |
| `entity_intelligence/legacy_reconcile.py::_ITEM_TEXT_KEYS` | Removed `"action"` — it no longer contributes to the whole-card contradiction check, matching the same "action is governed, untouched" principle |

Title/rationale/detail/expectedImpact are still fully scrubbed and still gate whole-card survival
exactly as before — only `action` itself is now protected, consistent with `orchestrator.py`'s own
pre-existing Phase 61A policy.

## Verification

Live regeneration, Manufacturing, after the fix:

```
action: 'Build secondary Record Count drivers so the outlook does not rest on Night.'
rationale: 'Restates the same evidence already covered under "Record Count growth concentrated in Night" — see...'
action: 'Investigate what powered recent Record Count performance and reinforce the repeatable drivers before the trajectory cools further.'
rationale: ''
```

Both recommendations now carry a real, populated `action`. 3 targeted regression suites
(`test_entity_surface_359.py`, `test_legacy_reconcile_395.py`) pass unchanged — the existing tests'
own fixtures for the OLD legacy-surface pattern ("Volume drove 100% of the change.", bare "Build
secondary drivers." with no entity) are untouched by this change, since those fixtures never carry
an `action` KEY at all (they're memo/presentation paragraph strings, not recommendation dicts) —
the exclusion is scoped precisely to the dict key, not the phrase.

## Recommendation Validity, before/after (fresh 14-canonical-domain corpus)

85.7% (12/14 recommendations valid) — up from 36.5% on the prior fresh-corpus baseline (Evaluator
Validation Sprint), exceeding this sprint's 60%+ target. Full numbers in `SPRINT2_BEFORE_AFTER.md`.
