# RFC-001 Implementation Report

Implements Repair Priority Item 1 from the Rendering Coherence Audit: give `decision_layer_block`
an optional `metric` override so it can use the canonical, already-selected executive headline
(`ca.metric`) instead of always independently deriving its own lead metric. Deliberately narrow —
no ranking, evidence, QA, schema, or rendering-logic change beyond this one parameter.

## What changed (5 files)

| File | Change |
|---|---|
| `decision_layer/engine.py` | `build_decision_layer` and `decision_layer_block` gained `metric: str \| None = None`. When supplied, `lead = metric` directly and `_lead_metric()` is never called. When `None` (default), behavior is byte-identical to before |
| `query_dashboard/builder.py` | `build_query_dashboard` gained `metric: str \| None = None`; passed to its `decision_layer_block(bundle, ranking=ranking, metric=metric)` call |
| `schema_assembler/memo_builder.py` | `build_executive_memo` gained `metric`; passed to its `decision_layer_block(bundle, metric=metric)` call |
| `schema_assembler/presentation_builder.py` | `build_presentation_skeleton` gained `metric`; passed to **both** of its `decision_layer_block(...)` calls (the decision slide and the top-level `decisionLayer` schema field) |
| `query_presentation/builder.py` | `build_query_presentation` gained `metric`, forwarded unchanged to `build_presentation_skeleton` — necessary plumbing not named in the RFC's file list, since this is the actual function `studio_session/orchestrator.py` calls; adding it was the only way to reach `build_presentation_skeleton` from the real call site. No other behavior touched |
| `studio_session/orchestrator.py::_generate` | The three real call sites (`build_query_dashboard`, `build_executive_memo`, `build_query_presentation`) now pass `metric=canonical.metric` |

No other caller of any of these five functions was touched — all other callers (found via
grep: `api/dashboard.py`, `api/studio.py`, `api/studio_semantic.py`, `api/connectors.py`,
`knowledge_audit/fallback_check.py`, and 10+ test files) get the new parameter's default (`None`)
and are byte-identical to pre-RFC-001 behavior by construction.

## Scope finding, discovered during implementation (not assumed from the RFC brief)

Reading `build_decision_layer` closely: the `lead` value (now overridable) is consumed in **exactly
one place** — `_forecast_outlook(lead, figures, forecasts)`, which becomes `schema.decisionLayer.
forecastOutlook`. It is **not** consulted anywhere in `_driver_card`/`_risk_card`/`_rec_card` — the
`drivers`/`risks`/`recommendations` arrays are rendered straight from `bundle.drivers`/`bundle.
risks`/`bundle.recommendations_v2`, each card carrying whatever `metric` field its own source
object already had (assigned when `driver_engine`/`risk_engine`/`recommendation_engine` ran, in
Phase 28, before `ca.metric` exists — untouched by this RFC).

`lead`/`outlook` also feeds `_situation_line` (the briefing's one-line "what happened" framing) —
but only as a **fallback**, used only when `_ordered_drivers(drivers)` is empty. When real drivers
exist, `_situation_line` uses the top driver's own `metric` field first, not the override. Verified
live (Manufacturing): the briefing summary still reads "Record Count is growing, with clear
contributing drivers..." even after this fix, because Manufacturing has driver cards (all citing
"Record Count") — this RFC does not touch that text. Full detail and verification:
`DECISION_LAYER_COHERENCE.md`.

**This means RFC-001, exactly as scoped, fixes `forecastOutlook.metric` and nothing else in
`decisionLayer`.** This is consistent with the Repair Priority document's own caveat ("does not
manufacture new evidence for a metric the bundle never covered") but is more precisely bounded than
that document's framing might suggest — worth stating plainly rather than letting
"Decision Layer coherence" read as fully solved.

## Tests

16 tests in `tests/test_decision_layer.py` (10 pre-existing + 6 new), all passing:
- `test_metric_override_used_for_forecast_outlook` — override changes `forecastOutlook.metric`
- `test_metric_override_none_preserves_lead_forecast_metric_default` — `None` = old behavior
- `test_metric_override_never_calls_lead_metric_fallback` — monkeypatches `_lead_metric` to raise;
  confirms it's never invoked when `metric` is supplied (the RFC's Step 2 requirement, verified not
  assumed)
- `test_metric_override_does_not_change_driver_or_risk_card_metric_fields` — confirms the scope
  boundary above
- `test_decision_layer_block_threads_metric_override` — the camelCase schema wrapper
- `test_decision_layer_block_byte_identical_when_metric_omitted` — backward compatibility

Full backend pytest suite run twice (before and after implementation): same 4 pre-existing baseline
Northwind/asyncio-event-loop failures both times, 0 new. Detail: `RFC001_REGRESSION.md`.
