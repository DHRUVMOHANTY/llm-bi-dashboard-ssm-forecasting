# Pipeline Trace — Full Package vs Single Artifact

Companion to [PACKAGE_CONSISTENCY_AUDIT.md](PACKAGE_CONSISTENCY_AUDIT.md). Traces the exact
call sequence for each of the four generation modes, from user message to persisted schema,
verified by direct code reading (`services/backend/studio_session/orchestrator.py`) and
confirmed live via `services/backend/ci/package_consistency_audit.py`.

## GENERATE (single surface — dashboard / memo / presentation)

```
apply_message(session, text)
  → classify(text, ...) → ActionKind.GENERATE, surface = "dashboard" | "memo" | "presentation"
  → _route(...)
      _update_plan(session.working_plan, action)
      ca = _build_canonical_analysis(session)        # ⬅ ONE build, this action only
      session.canonical_analysis = ca
      artifact = _generate(session, canonical=ca)     # ⬅ ONE schema, from `ca` — no re-derivation
      session.add_artifact(artifact)
      _run_single_surface_pipeline(session, artifact, ca)
          created = [artifact]                        # ⬅ by_kind has exactly ONE entry
          _inject_from_canonical(session, created, ca)
          _run_governance_gate(session, created)       # by_kind = {that one surface}
          _stamp_story_thesis(session, created)
          _narrate_surfaces(session, created)
          _final_render_cleanup(session, created)
          _stamp_explainability_all(session, created)
          _repersist_gated(session, created)
```

Note what is **absent** compared to PACKAGE below: `verify_consistency`,
`verify_rendered_consistency`, `verify_session_forecast_consistency`, `_verify_no_contamination`.
These four steps exist only in the PACKAGE branch (orchestrator.py lines ~177–189) — they are
multi-surface *comparison* gates, so a single-surface build genuinely has nothing for them to
compare against. This is architecturally necessary, not an oversight, but it does mean a
single-surface build skips a whole class of repair logic that a Full Package build gets for free
(see Finding 5 in the main audit).

## PACKAGE (Full Package)

```
apply_message(session, "build the full package on payroll cost")
  → classify(...) → ActionKind.PACKAGE   (triggered by the "full package" cue, studio_dialogue/classifier.py:40)
  → _route(...)
      _update_plan(session.working_plan, action)
      ca = _build_canonical_analysis(session)        # ⬅ ONE build — same function, called once
      session.canonical_analysis = ca
      created = []
      for surface in ("dashboard", "presentation", "memo"):
          session.working_plan.surface = surface
          art = _generate(session, canonical=ca)      # ⬅ 3 schemas, ALL from the SAME `ca`
          created.append(art)

      verify_consistency(session)                     # realigns archetype/insights/recs vs bundle
      verify_rendered_consistency(session)             # REPAIRS KPI value/delta/forecast drift vs Figure Registry
      verify_session_forecast_consistency(session)      # diagnostic: same forecast curve on every surface
      _verify_no_contamination(session, created)        # diagnostic: same dataset_id/bundle_id everywhere

      _inject_from_canonical(session, created, ca)      # decision/evidence/outcome/execution injection + thesis
      _run_governance_gate(session, created)            # by_kind = {dashboard, presentation, memo} — ALL THREE
      _stamp_story_thesis(session, created)
      _narrate_surfaces(session, created)
      _final_render_cleanup(session, created)
      _stamp_explainability_all(session, created)
      _repersist_gated(session, created)
```

## Step 6 answer: is `_build_canonical_analysis()` called once or many times?

**Once per action, always** — confirmed by reading `orchestrator.py` (`_route`, lines 111–218)
and by the live audit: `ca.metric`, `ca.forecasts`, `ca.decision_package.recommended_action`,
`ca.evidence_graph.{nodes,edges,traceability_score}`, `ca.outcome_model`, and
`ca.execution_plan` were byte-identical across `dashboard_only`, `memo_only`,
`presentation_only`, and `full_package` in `package_consistency_result.json`.

For **PACKAGE**, one `ca` is threaded into all three `_generate()` calls — dashboard, memo, and
presentation are built from the identical object, never re-derived per surface. This matches the
Phase 59A docstring's claim exactly.

**Caveat the mission's phrasing invites but the code does not support**: canonical analysis is
**not** cached across separate actions or sessions. If a user issues three separate turns —
"build a dashboard", then later "build a memo", then later "build a presentation" — each turn
calls `_build_canonical_analysis()` independently, three separate times, once per turn. This
live audit's four sessions are exactly that scenario (three independent single-surface builds).
The fact that `ca.metric`/`ca.forecasts`/`ca.decision_package`/etc. came out identical across all
three is a consequence of every step in `_build_canonical_analysis` being deterministic (seeded
forecasting, no LLM, no wall-clock-dependent logic) given the same session config and prompt —
it is not enforced by any cache or reuse mechanism across actions. See
[CANONICAL_ANALYSIS_REUSE.md](CANONICAL_ANALYSIS_REUSE.md) for the full implication of this
distinction.

## Step 7: divergence check, per field

| Field | dashboard_only | memo_only | presentation_only | full_package | Divergent? |
|---|---|---|---|---|---|
| Headline KPI (`ca.metric`) | Payroll Cost | Payroll Cost | Payroll Cost | Payroll Cost | No |
| Forecast metric + values | identical arrays | identical | identical | identical | No |
| Drivers (canonical, in `ca`) | n/a (not surfaced on dashboard pre-strip) | IT/LPG/Refinery, 4 entries | same 4 entries | same 4 entries | See note below |
| Risks (canonical) | n/a (stripped) | concentration + deceleration, 2 entries | same 2 entries | same 2 entries | See note below |
| Recommendations (canonical) | n/a (stripped) | Diversify / Mitigate, 2 entries | same 2 entries | same 2 entries | See note below |
| Business Objective (`ca.reasoning`) | null (EBRE did not resolve an objective on this dataset) | null | null | null | No |
| Confidence (Leadership Decision, `decisionLayer.leadershipDecision.confidence`) | 43.2 (Low) | 43.2 (Low) | 43.2 (Low) | 43.2 (Low) | No |
| Confidence (Story Thesis, `storyThesis.confidence`) | **0.432** | **0.83** | **0.83** | **0.83** | **Yes — Finding 4** |
| Narrative headline | "Payroll Cost Has Plateaued" | same | same | same | No |
| Decision Layer / Governance verdict | quarantined, 58/100 | passed, 98/100 | passed, 99/100 | quarantined (all 3), 19/100 | **Yes — Finding 3** |

Note on Drivers/Risks/Recommendations: these come from the SAME `decision_layer_block()` call
(`query_dashboard/builder.py:397` calls it identically to memo/presentation builders) — the
dashboard's copy was present at generation time but was then stripped by its own quarantine
(`governance_gate/quarantine.py:64-69` pops `briefing`/`drivers`/`risks`/`recommendations`/
`forecastOutlook` from `decisionLayer`, keeping only `leadershipDecision`). This is downstream of
Finding 3, not an independent divergence in the canonical analysis.

## Open item flagged, not resolved (out of scope for this audit)

Whether the Story Thesis confidence gap (0.432 vs 0.83) is caused *purely* by the dashboard's
quarantine stripping its decisionLayer content before `compose_from_decision_layer` reads it, or
whether `narrative_graph.compose_from_decision_layer` itself would produce a lower number from an
UN-quarantined dashboard's decisionLayer, was not fully isolated by this test (dashboard-only
happened to be the one quarantined mode on this dataset). A clean follow-up would repeat this
audit on a dataset/metric where dashboard-only does **not** trip the governance gate, to see
whether the thesis still diverges from memo/presentation-only. Not attempted here — the mission
scopes this audit to identification and root-cause tracing, not further fixes or new tests beyond
what was needed to name the responsible module.
