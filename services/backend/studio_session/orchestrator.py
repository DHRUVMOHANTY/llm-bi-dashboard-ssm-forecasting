"""
Turn orchestrator (Phase 21, slice 1).

``apply_message`` is one conversational turn: classify the message → update the working
plan → route to the deterministic builders → persist the artifact into the existing
registries (so the current viewers render it) → append the turn history. Questions are
answered from the unified findings; undo reverts the last artifact.

No LLM and no new cognition: this is pure orchestration of engines already built. The
semantic runtime remains the only source of numbers; the studio just decides *which*
deterministic surface to (re)build and centres it on the conversation's focus.

Phase 59A — Canonical Analysis Unification
==========================================
Every GENERATE / PACKAGE action builds exactly ONE CanonicalExecutiveAnalysis that holds
the complete intelligence chain (bundle → plan → findings → ranking → root_cause →
narrative_authority → decision_package → evidence_graph → outcome_model → execution_plan).
All surface renderers (dashboard, presentation, memo) consume this object read-only via
``_inject_from_canonical``; no renderer independently re-derives business intelligence.

PACKAGE:          ONE canonical → 3 schemas → _inject_from_canonical (all 3)
GENERATE single:  ONE canonical → 1 schema  → _inject_from_canonical (that 1)

The Full Package and individual artifact generation now produce identical business
intelligence; only layout / presentation differs.
"""

from __future__ import annotations

from metric_engine.models import Additivity
from runtime_query_engine import default_engine
from semantic_cognition_adapter import derive_findings
from semantic_cognition_adapter.selectors import coherent_focus, primary_time_dimension
from studio_dialogue import ActionKind, StudioAction, classify
from studio_semantic import resolve_semantic_focus

from .canonical_analysis import CanonicalExecutiveAnalysis
from .models import StudioArtifact, StudioSession, StudioTurn, WorkingPlan
from .store import default_store


# ── session lifecycle ──────────────────────────────────────────────────────────────

def create_session(config) -> StudioSession:
    """Open a studio session on a connected source, caching its askable vocabulary."""
    bundle = default_engine.get_bundle(config)
    model, catalog = bundle.model, bundle.catalog
    additive, ratios = [], []
    for m in model.all_measures():
        d = catalog.get(m.name)
        (ratios if d and d.additivity is Additivity.NON_ADDITIVE else additive).append(m.name)
    session = StudioSession(
        id=default_store.new_id(), source_name=model.name, config=config,
        measures=additive, ratios=ratios,
        dimensions=[d.name for d in model.all_dimensions()],
        time_dimension=primary_time_dimension(model),
        forecastable=bool(primary_time_dimension(model)),
    )
    return default_store.create(session)


# ── one turn ────────────────────────────────────────────────────────────────────────

def apply_message(session: StudioSession, text: str) -> StudioTurn:
    bundle = default_engine.get_bundle(session.config)
    action = classify(text, bundle.model, bundle.catalog,
                      bool(session.artifacts), session.working_plan.surface,
                      {a.kind for a in session.artifacts})

    # Constrain a generation focus to one coherent grain so every surface (and the reply
    # echo) reflects what's actually buildable — never a cross-fact / descriptive pile.
    if action.kind in (ActionKind.GENERATE, ActionKind.REFOCUS, ActionKind.CHANGE_SURFACE,
                        ActionKind.PACKAGE) and (action.focus_measures or action.focus_dimensions):
        action.focus_measures, action.focus_dimensions = coherent_focus(
            bundle.model, action.focus_measures, action.focus_dimensions)

    # Accumulate the natural-language intent so the Phase 22.5 dashboard intelligence
    # (themed sections, executive summary, forecast, quality) reads the same prompt a
    # direct generation would — one intelligence, every door (Phase 23 slice 6).
    if action.kind in (ActionKind.GENERATE, ActionKind.PACKAGE):
        session.working_plan.prompt = text
    elif action.kind in (ActionKind.REFOCUS, ActionKind.CHANGE_SURFACE, ActionKind.FORECAST):
        session.working_plan.prompt = (
            f"{session.working_plan.prompt} {text}".strip() if session.working_plan.prompt else text)

    session.turns.append(StudioTurn(index=len(session.turns), role="user",
                                    text=text, action=action.kind.value))

    reply, artifact_id = _route(session, action, text, bundle)

    # v1.2 Task 5 — prompt vs dataset validation: never silently substitute a domain the user
    # didn't ask for. Only checked on a generation turn (a Q&A/refine turn names no new focus).
    if action.kind in (ActionKind.GENERATE, ActionKind.REFOCUS, ActionKind.CHANGE_SURFACE,
                        ActionKind.PACKAGE):
        try:
            from studio_semantic import validate_prompt_alignment
            notice = validate_prompt_alignment(text, [m.name for m in bundle.model.all_measures()])
            if notice:
                reply = f"{notice['message']} {reply}"
        except Exception:
            pass

    turn = StudioTurn(index=len(session.turns), role="studio", text=reply,
                      action=action.kind.value, reply=reply, artifact_id=artifact_id)
    session.turns.append(turn)
    from datetime import datetime
    session.updated_at = datetime.utcnow()
    return turn


def _route(session: StudioSession, action: StudioAction, text: str, bundle):
    k = action.kind

    # Forecast: add a live Mamba SSM forecast widget to the current dashboard. Only fall
    # back to generating a forecast-ready surface when there's no dashboard to add it to.
    if k == ActionKind.FORECAST:
        cur = session.current_artifact()
        if cur is not None and cur.kind == "dashboard":
            from .element_ops import add_element
            action.element_type = "forecast"
            if not action.focus_measures:
                # Forecast the strategic headline (Revenue), not the first operational
                # measure — same metric-intelligence priority as everywhere else.
                action.focus_measures = [_headline_measure(bundle)] or session.measures[:1]
            return add_element(session, cur, action), cur.id
        _update_plan(session.working_plan, action)
        ca = _build_canonical_analysis(session)
        session.canonical_analysis = ca
        artifact = _generate(session, canonical=ca)
        session.add_artifact(artifact)
        _run_single_surface_pipeline(session, artifact, ca)
        return (f"Built a forecast-ready {artifact.kind}{_focus_phrase(session.working_plan)}.",
                artifact.id)

    # ── Phase 59A: single-surface generation — ONE canonical analysis, full pipeline ──
    if k in (ActionKind.GENERATE, ActionKind.REFOCUS, ActionKind.CHANGE_SURFACE):
        _update_plan(session.working_plan, action)
        # Build the ONE canonical analysis for this request. All intelligence is computed
        # here; _generate merely assembles the schema from it (no independent analysis).
        ca = _build_canonical_analysis(session)
        session.canonical_analysis = ca
        artifact = _generate(session, canonical=ca)
        session.add_artifact(artifact)
        # Phase 59A: run the FULL pipeline even for single-surface builds so dashboard-
        # only, presentation-only and memo-only produce the same business intelligence as
        # the Full Package. Previously these three steps were PACKAGE-only.
        _run_single_surface_pipeline(session, artifact, ca)
        verb = {
            ActionKind.GENERATE: "Built",
            ActionKind.REFOCUS: "Refocused into",
            ActionKind.CHANGE_SURFACE: "Reframed as",
        }[k]
        reply = f"{verb} a {artifact.kind}{_focus_phrase(session.working_plan)}."
        return reply, artifact.id

    # ── Phase 59A: PACKAGE — ONE canonical analysis shared across all three surfaces ──
    if k == ActionKind.PACKAGE:
        _update_plan(session.working_plan, action)
        # Phase 59A: build the canonical analysis ONCE. Every surface renderer below
        # consumes this single object; none independently re-derives business logic.
        ca = _build_canonical_analysis(session)
        session.canonical_analysis = ca
        # Persist bundle/plan on session so consistency gates and later turns can read them.
        if ca.bundle is not None:
            session.analytics_bundle = ca.bundle
        if ca.plan is not None:
            session.analysis_plan = ca.plan
        created = []
        for surface in ("dashboard", "presentation", "memo"):
            session.working_plan.surface = surface
            art = _generate(session, canonical=ca)
            session.add_artifact(art)
            created.append(art)
        # Phase 28 P8: full cross-surface consistency — verify archetype, top insights,
        # recommendations, forecast, and narrative against the bundle, realigning any
        # divergence from it (supersedes the archetype-only S7 gate).
        from enterprise_narrative.artifact_consistency import (
            verify_consistency, verify_rendered_consistency)
        verify_consistency(session)
        # Phase 29A.3: fail-closed gate on RENDERED board figures (manifest vs Figure Registry).
        # Value drift is repaired from the registry; structural drift is rejected.
        verify_rendered_consistency(session)
        # Phase 30: forecast consistency — assert every surface rendered the SAME forecast curve /
        # horizon / model as the metric's artifact; stamp the Analytics Consistency Report.
        from analytic_artifact import verify_session_forecast_consistency
        verify_session_forecast_consistency(session)
        # Phase 30.6: cross-dataset contamination guard — every surface in this package must carry
        # the SAME dataset_id + bundle_id. A divergence means a stale/wrong artifact leaked in.
        _verify_no_contamination(session, created)
        # Phase 59A: inject the ONE canonical analysis into all three surfaces — replaces the old
        # _inject_entity_intelligence call. All intelligence objects are pre-computed in `ca`;
        # this step stamps them onto schemas and computes the story thesis from the first schema.
        _inject_from_canonical(session, created, ca)
        # GOVERNANCE GATE (final, uniform, dataset-agnostic): direction → conformance →
        # traceability → canonical fact gate → FAIL-CLOSED quarantine. One layer for every
        # archetype; the last word on what reaches the screen. Supersedes the old fail-open
        # fact check + stasis-only reconciliation.
        _run_governance_gate(session, created)
        # Phase 45 — stamp the canonical executive THESIS onto every surface AFTER the gate, so the
        # gate's per-surface text scrubbing can't blank it.
        _stamp_story_thesis(session, created)
        # Phase 45C — the EXECUTIVE NARRATOR: re-voices governed prose (number-safe, deterministic).
        _narrate_surfaces(session, created)
        # FINAL RENDER CLEANUP — the very last thing to touch the schemas.
        _final_render_cleanup(session, created)
        # Phase 54I — re-stamp the pristine unified Explainability provenance as the LAST additive
        # step so governance/narrator/cleanup passes can't have mutated it.
        _stamp_explainability_all(session, created)
        # RE-PERSIST GATED — write the gated schemas back to disk.
        _repersist_gated(session, created)

        dash = next((a for a in created if a.kind == "dashboard"), created[0])
        session.active_artifact_id = dash.id
        session.working_plan.surface = dash.kind
        kinds = ", ".join(a.kind for a in created)
        return (f"Built the full package ({kinds}){_focus_phrase(session.working_plan)} — "
                f"one analysis, three surfaces, same story."), dash.id

    if k == ActionKind.SWITCH:
        target = session.latest_of_kind(action.surface) if action.surface else None
        if target is None:
            return (f"You don't have a {action.surface or 'that surface'} yet — "
                    f"say 'make a {action.surface or 'dashboard'}' and I'll build one."), None
        session.active_artifact_id = target.id
        session.working_plan.surface = target.kind
        return f"Switched to the {target.kind} '{target.title}'.", target.id

    if k in (ActionKind.REMOVE_ELEMENT, ActionKind.ADD_ELEMENT):
        from .element_ops import add_element, remove_element
        cur = session.current_artifact()
        if cur is None:
            return "Generate a surface first, then I can add or remove elements.", None
        handler = remove_element if k == ActionKind.REMOVE_ELEMENT else add_element
        return handler(session, cur, action), cur.id

    if k == ActionKind.QUESTION:
        return _answer(text, session, bundle), (
            session.current_artifact().id if session.current_artifact() else None)

    if k == ActionKind.UNDO:
        # Edit-stack undo first: pop the last override on the current artifact.
        cur = session.current_artifact()
        if cur and session.overrides.get(cur.id):
            last = session.overrides[cur.id].pop()
            from studio_overrides import persist_effective
            persist_effective(session, cur)
            return f"Undid the last edit ({last.label or last.kind}).", cur.id
        # Otherwise revert the whole artifact (slice 1 behaviour).
        if session.artifacts:
            removed = session.current_artifact() or session.artifacts[-1]
            session.artifacts = [a for a in session.artifacts if a.id != removed.id]
            session.schemas.pop(removed.id, None)
            session.overrides.pop(removed.id, None)
            cur = session.artifacts[-1] if session.artifacts else None
            session.active_artifact_id = cur.id if cur else None
            tail = f" Back to the {cur.kind} '{cur.title}'." if cur else " Nothing left to show."
            return f"Reverted '{removed.title}'.{tail}", (cur.id if cur else None)
        return "Nothing to undo yet.", None

    if k == ActionKind.REFINE_TEXT:
        from studio_refine import refine_current
        cur = session.current_artifact()
        if cur is None:
            return ("Nothing to reword yet — generate a dashboard or deck first."), None
        result = refine_current(session, cur, text)
        return result.message, cur.id

    return ("I didn't catch a clear ask — try 'dashboard on revenue by region' or ask about a metric."), None


# ── Phase 59A: single-surface full pipeline ──────────────────────────────────────────

def _run_single_surface_pipeline(session: StudioSession, artifact: StudioArtifact,
                                  ca: CanonicalExecutiveAnalysis) -> None:
    """Phase 59A: run the full intelligence → governance pipeline for a single-surface
    GENERATE action. Previously only the PACKAGE path did this; now every surface build
    runs the same pipeline so dashboard-only / presentation-only / memo-only produce the
    same business intelligence as the Full Package.

    Never fatal — every step wraps its own try/except and degrades gracefully."""
    created = [artifact]
    _inject_from_canonical(session, created, ca)
    _run_governance_gate(session, created)
    _stamp_story_thesis(session, created)
    _narrate_surfaces(session, created)
    _final_render_cleanup(session, created)
    _stamp_explainability_all(session, created)
    _repersist_gated(session, created)


# ── plan + generation ────────────────────────────────────────────────────────────────

def _update_plan(plan: WorkingPlan, action: StudioAction) -> None:
    if action.surface:
        plan.surface = action.surface
    if action.focus_measures:
        plan.focus_measures = action.focus_measures
    if action.focus_dimensions:
        plan.focus_dimensions = action.focus_dimensions
    if action.time_grain:
        plan.time_grain = action.time_grain
    if action.archetype is not None:
        plan.archetype = action.archetype
    if action.verbosity:
        plan.verbosity = action.verbosity
    if action.theme:
        plan.theme = action.theme


def _session_intelligence(session: StudioSession, *, adapter=None):
    """Phase 28: build the shared RequestIntelligence (one bundle + plan + forecast) for this
    session, via the Intelligence Layer. Sync turn → run the async build in a private loop
    (same pattern as _studio_forecasts). Non-fatal: returns None if the runtime is down.

    ``adapter`` — the session's Phase 54B Narrative Adapter (Phase 65A), forwarded so the
    risk/recommendation engines assembled inside get the same additive business enrichment
    Decision Intelligence already receives further downstream."""
    import asyncio

    from analysis_planner import controls_from_working_plan
    from intelligence_layer import build_semantic_intelligence
    wp = session.working_plan
    try:
        return asyncio.run(build_semantic_intelligence(
            session.config, prompt=wp.prompt or None,
            controls=controls_from_working_plan(wp), time_grain=wp.time_grain,
            adapter=adapter))
    except Exception:
        return None


# ── Phase 59A: Canonical Analysis builder ────────────────────────────────────────────

def _build_canonical_analysis(session: StudioSession) -> CanonicalExecutiveAnalysis:
    """Phase 59A — build the ONE CanonicalExecutiveAnalysis for this request.

    Computes the complete intelligence chain in order:
      Phase 28: intelligence bundle (bundle + plan + forecasts + findings + ranking)
      Phase 35: root-cause analysis
      Phase 36: narrative authority (+ Phase 43 semantic grounding)
      Phase 37: decision package
      Phase 37.5: evidence graph
      Phase 38: outcome model
      Phase 39: execution plan

    Story thesis and story plan are NOT built here — they require a surface schema
    (specifically the decisionLayer + leadershipDecision blocks) and are computed
    lazily during _inject_from_canonical.

    All steps are non-fatal: a failure degrades that field to None and the downstream
    injection guards on None before using it.
    """
    import logging
    log = logging.getLogger(__name__)

    ca = CanonicalExecutiveAnalysis()

    # Phase 65A: build the adapter FIRST (it depends only on the session's resolved schema, not
    # on the bundle) so Phase 28's risk/recommendation engines can receive it too — previously
    # only Decision Intelligence (below) saw it, leaving every other domain's risks/recommendations
    # unable to consult authored business context even when the pack resolved confidently.
    adapter = _session_adapter(session)

    # ── Phase 28: shared intelligence ─────────────────────────────────────────────
    intel = _session_intelligence(session, adapter=adapter)
    if intel is not None:
        ca.bundle = intel.bundle
        ca.plan = intel.plan
        ca.forecasts = intel.forecasts or {}
        ca.findings = intel.findings
        ca.ranking = intel.ranking
        ca.evidence_coverage = intel.evidence_coverage

    # ── Metric ranking + headline metric ──────────────────────────────────────────
    if ca.ranking is None:
        ca.ranking = _semantic_ranking(session.config)
    ca.metric = _headline_from_ranking(ca.ranking, ca.bundle, adapter=adapter,
                                       evidence_coverage=ca.evidence_coverage) or "Revenue"

    # ── RFC-003: Evidence Coverage Promotion ──────────────────────────────────────
    # evidence_coverage already computed drivers/risks/recommendations for ca.metric (Evidence
    # Coverage Sprint's wide candidate sweep, using the SAME engines the narrow path uses) —
    # promote that already-computed evidence onto the bundle now, before any downstream reasoning
    # (Business Plausibility, EBRE, root cause, narrative authority, decision package) consumes
    # it, so every consumer sees evidence anchored to the metric the headline actually names. No
    # new evidence is generated; a no-op when evidence_coverage has no entry for ca.metric.
    if ca.bundle is not None and ca.evidence_coverage is not None:
        try:
            from evidence_coverage import promote_evidence
            promote_evidence(ca.bundle, ca.evidence_coverage, ca.metric)
        except Exception as e:
            log.warning("RFC-003 evidence promotion skipped: %s", e)

    # ── Phase 66B: Business Plausibility Validation ───────────────────────────────
    # Runs on the bundle BEFORE root-cause/narrative/decision-chain reasoning consumes it, so a
    # sanitized figure registry (impossible metric values suppressed, non-finite derived KPIs
    # marked NOT COMPUTABLE) is what every downstream engine sees — never fatal, byte-identical
    # when the bundle is unavailable.
    try:
        import business_plausibility as _bp
        briefing_for_plausibility = getattr(ca.plan, "briefing", None)
        ca.plausibility = _bp.validate(ca.bundle, briefing=briefing_for_plausibility,
                                       adapter=adapter, metric=ca.metric)
        _bp.sanitize(ca.bundle, ca.plausibility)
    except Exception as e:
        log.warning("Phase 66B business plausibility skipped: %s", e)

    # ── Phase 69: Executive Business Reasoning Engine ─────────────────────────────
    # Runs immediately after Business Plausibility, before root-cause/decision-chain reasoning —
    # reasons about business objectives and KPI relationships (never the single headline metric
    # in isolation). Additive: never mutates the bundle/drivers/risks it reasons over.
    try:
        from executive_business_reasoning import reason as _ebre_reason
        ca.reasoning = _ebre_reason(ca.bundle, adapter=adapter, briefing=briefing_for_plausibility,
                                    metric=ca.metric, domain=_resolve_domain_for_plan(session, adapter))
    except Exception as e:
        log.warning("Phase 69 executive business reasoning skipped: %s", e)

    # ── Phase 35: root-cause analysis ─────────────────────────────────────────────
    try:
        from entity_intelligence import analyze_root_cause
        ca.root_cause = analyze_root_cause(session.config, ca.metric)
    except Exception as e:
        log.warning("Phase 35 root cause skipped: %s", e)

    # ── Phase 36: narrative authority ─────────────────────────────────────────────
    # (adapter already built above, at the top of this function, for Phase 28's risk/rec engines)
    try:
        from executive_narrative import build_narrative_authority
        legacy_hint = getattr(ca.bundle, "archetype_id", None)
        ca.narrative_authority = build_narrative_authority(
            ca.root_cause, legacy_hint=legacy_hint, adapter=adapter)

        # Phase 43: ground the canonical narrative in the detected domain's vocabulary.
        try:
            from semantic_enrichment import ground_narrative
            enrichment = default_engine.get_bundle(session.config).model.enrichment
            grep = ground_narrative(ca.narrative_authority, enrichment, metric=ca.metric)
            if grep.get("grounded"):
                log.info("Phase 43 narrative grounded (%s): '%s'",
                         grep.get("domain"), grep.get("after"))
        except Exception as e:
            log.warning("Phase 43 narrative grounding skipped: %s", e)

        log.info("Phase 36 narrative authority built: %s '%s'",
                 ca.narrative_authority.archetype, ca.narrative_authority.headline)
    except Exception as e:
        log.warning("Phase 36 narrative authority skipped: %s", e)

    # ── Phase 37: decision package ────────────────────────────────────────────────
    if ca.narrative_authority is not None:
        try:
            from decision_intelligence import build_decision_package
            ca.decision_package = build_decision_package(
                metric=ca.metric, authority=ca.narrative_authority,
                rc=ca.root_cause, bundle=ca.bundle,
                ranking=ca.ranking, adapter=adapter)
            log.info("Phase 37 decision package built: '%s' (sufficient=%s)",
                     ca.decision_package.recommended_action,
                     ca.decision_package.sufficient)
        except Exception as e:
            log.warning("Phase 37 decision package skipped: %s", e)

        # Phase 69 Module 9, second pass: a contradiction between the FINAL recommended action
        # and the observed KPI trend only exists once the decision package does.
        if ca.reasoning is not None:
            try:
                from executive_business_reasoning import refresh_contradictions
                refresh_contradictions(ca.reasoning, ca.bundle, adapter,
                                       briefing=briefing_for_plausibility,
                                       decision_pkg=ca.decision_package)
            except Exception as e:
                log.warning("Phase 69 contradiction refresh skipped: %s", e)

    # ── Phase 37.5: evidence graph ────────────────────────────────────────────────
    if ca.decision_package is not None:
        try:
            from evidence_graph import build_evidence_graph
            ca.evidence_graph = build_evidence_graph(
                pkg=ca.decision_package, rc=ca.root_cause,
                authority=ca.narrative_authority, bundle=ca.bundle)
            log.info("Phase 37.5 evidence graph built: %d nodes, %d edges, traceability %s",
                     len(ca.evidence_graph.nodes), len(ca.evidence_graph.edges),
                     ca.evidence_graph.traceability_score)
        except Exception as e:
            log.warning("Phase 37.5 evidence graph skipped: %s", e)

    # ── Phase 38: outcome model ───────────────────────────────────────────────────
    if ca.decision_package is not None:
        try:
            from outcome_modeling import build_scenarios
            ca.outcome_model = build_scenarios(ca.decision_package, graph=ca.evidence_graph)
            log.info("Phase 38 outcome model built: '%s' (%s, uncertain=%s)",
                     ca.outcome_model.scenario.expected_outcome,
                     ca.outcome_model.scenario.confidence, ca.outcome_model.uncertain)
        except Exception as e:
            log.warning("Phase 38 outcome modeling skipped: %s", e)

    # ── Phase 39: execution plan ──────────────────────────────────────────────────
    if ca.decision_package is not None:
        try:
            from execution_intelligence import build_execution_plan
            domain = _resolve_domain_for_plan(session, adapter)
            ca.execution_plan = build_execution_plan(
                ca.decision_package, outcome=ca.outcome_model,
                graph=ca.evidence_graph, rc=ca.root_cause, domain=domain)
            log.info("Phase 39 execution plan built: owner=%s, validate_first=%s, %d actions",
                     ca.execution_plan.owner_type, ca.execution_plan.validation_first,
                     len(ca.execution_plan.actions))
        except Exception as e:
            log.warning("Phase 39 execution plan skipped: %s", e)

    return ca


# ── Phase 59A: inject canonical analysis into surface schemas ─────────────────────────

def _inject_from_canonical(session: StudioSession, created: list,
                           ca: CanonicalExecutiveAnalysis) -> dict:
    """Phase 59A — stamp the ONE canonical executive analysis onto every surface schema.

    This function replaces _inject_entity_intelligence. All intelligence objects come from
    the pre-built CanonicalExecutiveAnalysis; nothing is re-derived here. The injection
    steps stamp them onto schemas (in place) and run the cross-surface post-processing:
    narrative unification, relevance curation, and the narrative graph / story.

    Story thesis and story plan are computed here (lazily, from the first surface schema's
    decisionLayer block) and cached on `ca` so successive surface builds in the same action
    get the identical thesis/plan.

    Never fatal — every step is wrapped in try/except and degrades gracefully.
    """
    import logging
    log = logging.getLogger(__name__)

    if ca is None:
        return {}

    changes: dict = {}
    by_kind = {a.kind: session.schemas.get(a.id, {}) or {} for a in created}
    adapter = _session_adapter(session)

    metric = ca.metric
    rc = ca.root_cause
    authority = ca.narrative_authority

    # ── Phase 35.8/35.9: entity root-cause injection ──────────────────────────────
    if rc is not None:
        try:
            from entity_intelligence import inject_memo, inject_presentation, scrub_schema
            if by_kind.get("presentation"):
                changes["presentation"] = inject_presentation(by_kind["presentation"], rc, metric)
            if by_kind.get("memo"):
                changes["memo"] = inject_memo(by_kind["memo"], rc, metric)
            if by_kind.get("dashboard"):
                n = scrub_schema(by_kind["dashboard"])
                if n:
                    changes["dashboard"] = [f"scrubbed {n} banned-phrase sentence(s)"]
        except Exception as e:
            log.warning("Phase 35 root-cause injection skipped: %s", e)

    # ── Phase 36: narrative authority — unify story across all surfaces ───────────
    if authority is not None:
        try:
            from executive_narrative import apply_narrative_authority, audit_narrative
            nchanges = apply_narrative_authority(by_kind, authority)
            report = audit_narrative(by_kind)
            for kind, sch in by_kind.items():
                if sch is not None:
                    sch["narrativeConsistency"] = report.to_dict()
            changes["narrative"] = [c for v in nchanges.values() for c in v]
            log.info("Phase 36 narrative applied: %s '%s' (score %d)",
                     authority.archetype, authority.headline, report.narrative_consistency_score)
        except Exception as e:
            log.warning("Phase 36 narrative authority injection skipped: %s", e)

    # ── Phase 36.5: Executive Relevance — curate what reaches the executive ───────
    if authority is not None:
        try:
            from executive_relevance import curate_package
            nmetrics = {metric.lower(), "revenue", "customer", "forecast",
                        "concentration", "margin", "profit"}
            crep = curate_package(by_kind, ranking=ca.ranking, narrative_metrics=nmetrics,
                                  deck="executive")
            changes["relevance"] = (
                [f"-KPI {m}" for m in crep.removed_metrics]
                + [f"-slide {s}" for s in crep.removed_slides]
                + [f"-chart {c}" for c in crep.removed_charts])
            log.info("Phase 36.5 curated: kept KPIs %s, removed %d/%d/%d",
                     crep.kept_kpis, len(crep.removed_metrics),
                     len(crep.removed_slides), len(crep.removed_charts))
        except Exception as e:
            log.warning("Phase 36.5 relevance curation skipped: %s", e)

    # ── Phase 37: Decision Intelligence injection ─────────────────────────────────
    pkg = ca.decision_package
    if pkg is not None:
        try:
            from decision_intelligence import (
                inject_dashboard as di_dash,
                inject_memo as di_memo,
                inject_presentation as di_pres,
            )
            dchanges: list[str] = []
            if by_kind.get("dashboard"):
                dchanges += di_dash(by_kind["dashboard"], pkg)
            if by_kind.get("memo"):
                dchanges += di_memo(by_kind["memo"], pkg)
            if by_kind.get("presentation"):
                dchanges += di_pres(by_kind["presentation"], pkg)
            changes["decision"] = dchanges
            log.info("Phase 37 decision injected on %d surfaces", len(dchanges))
        except Exception as e:
            log.warning("Phase 37 decision injection skipped: %s", e)

    # ── Phase 37.5: Evidence Graph injection ──────────────────────────────────────
    eg = ca.evidence_graph
    if eg is not None:
        try:
            from evidence_graph import (
                evidence_graph_block,
                inject_dashboard as eg_dash,
                inject_memo as eg_memo,
                inject_presentation as eg_pres,
            )
            eg_block = evidence_graph_block(eg, pkg=pkg)
            echanges: list[str] = []
            if by_kind.get("dashboard"):
                echanges += eg_dash(by_kind["dashboard"], eg, eg_block)
            if by_kind.get("memo"):
                echanges += eg_memo(by_kind["memo"], eg, eg_block)
            if by_kind.get("presentation"):
                echanges += eg_pres(by_kind["presentation"], eg, eg_block)
            changes["evidence"] = echanges
        except Exception as e:
            log.warning("Phase 37.5 evidence injection skipped: %s", e)

    # ── Phase 38: Outcome Model injection ─────────────────────────────────────────
    outcome_model = ca.outcome_model
    if outcome_model is not None:
        try:
            from outcome_modeling import (
                inject_dashboard as om_dash,
                inject_memo as om_memo,
                inject_presentation as om_pres,
            )
            ochanges: list[str] = []
            if by_kind.get("dashboard"):
                ochanges += om_dash(by_kind["dashboard"], outcome_model)
            if by_kind.get("memo"):
                ochanges += om_memo(by_kind["memo"], outcome_model)
            if by_kind.get("presentation"):
                ochanges += om_pres(by_kind["presentation"], outcome_model)
            changes["outcome"] = ochanges
        except Exception as e:
            log.warning("Phase 38 outcome injection skipped: %s", e)

    # ── Phase 39: Execution Plan injection ────────────────────────────────────────
    plan_ex = ca.execution_plan
    if plan_ex is not None:
        try:
            from execution_intelligence import (
                inject_dashboard as ex_dash,
                inject_memo as ex_memo,
                inject_presentation as ex_pres,
            )
            xchanges: list[str] = []
            if by_kind.get("dashboard"):
                xchanges += ex_dash(by_kind["dashboard"], plan_ex)
            if by_kind.get("memo"):
                xchanges += ex_memo(by_kind["memo"], plan_ex)
            if by_kind.get("presentation"):
                xchanges += ex_pres(by_kind["presentation"], plan_ex)
            changes["execution"] = xchanges
        except Exception as e:
            log.warning("Phase 39 execution injection skipped: %s", e)

    # ── Phase 44/45/46: Narrative Graph → Story Thesis → Layout Slides → Story Plan ──
    # compose_from_decision_layer reads the decisionLayer block (stamped by the BUILDER)
    # and the leadershipDecision block (stamped above by di_dash/di_pres/di_memo).
    # We use the first available surface (presentation preferred, then dashboard, then memo)
    # as the source so this works for single-surface builds too.
    if authority is not None:
        try:
            from narrative_graph import (
                compose_from_decision_layer, compose_thesis, inject_layout_slides)
            pres = by_kind.get("presentation")
            dash = by_kind.get("dashboard")
            memo = by_kind.get("memo")
            source = pres or dash or memo   # Phase 59A: memo as final fallback
            if source is not None:
                subject = ((source.get("branding") or {}).get("companyName")
                           or metric or "the business")
                graph = compose_from_decision_layer(
                    source.get("decisionLayer") or {}, subject=subject,
                    leadership=source.get("leadershipDecision") or {},
                    headline=authority.headline, archetype=authority.archetype)

                # Phase 45 — canonical executive thesis. Compute once and cache on the
                # canonical analysis so every surface in this action gets the SAME thesis.
                if ca.story_thesis is None:
                    thesis = compose_thesis(graph)
                    if thesis is not None:
                        ca.story_thesis = thesis.to_dict()
                        changes["thesis"] = [thesis.headline]
                        log.info("Phase 45 story thesis composed: '%s'", thesis.headline)
                else:
                    # Re-derive the thesis object from the cached dict so plan_story works.
                    thesis = compose_thesis(graph)

                # Publish to session so _stamp_story_thesis can run unchanged.
                if ca.story_thesis is not None:
                    session.story_thesis = ca.story_thesis

                # Phase 44: inject Risk/Comparison/Opportunity layout slides.
                if pres is not None:
                    lchanges = inject_layout_slides(pres, graph)
                    if lchanges:
                        changes["layouts"] = lchanges
                        log.info("Phase 44 layouts injected: %s", lchanges)

                    # Phase 46: StoryPlan — ordered persuasive arc + focal Big Number.
                    # Cache on ca so single-surface builds get the same plan as PACKAGE.
                    thesis_obj = thesis if ca.story_thesis else None
                    if thesis_obj is not None:
                        try:
                            from presentation_planner import (
                                apply_story_plan, inject_focal_beats, plan_story)
                            if ca.story_plan is None:
                                ca.story_plan = plan_story(graph, thesis_obj, adapter=adapter)
                            fchanges = inject_focal_beats(pres, graph, ca.story_plan)
                            pchanges = apply_story_plan(pres, ca.story_plan)
                            if fchanges or pchanges:
                                changes["storyPlan"] = fchanges + pchanges
                                log.info("Phase 46 story plan applied: %s", fchanges + pchanges)
                        except Exception as e:
                            log.warning("Phase 46 story plan skipped: %s", e)
        except Exception as e:
            log.warning("Phase 44/45/46 narrative injection skipped: %s", e)

    # Stash the ONE governed authority + headline metric so the governance gate can run.
    if authority is not None:
        session.reconcile_ctx = {"authority": authority, "metric": metric}

    if changes:
        log.info("Phase 59A canonical injection (%s): %s", metric,
                 {k: len(v) for k, v in changes.items()})
    return changes


# ── generation ────────────────────────────────────────────────────────────────────────

def _build_session_adapter(session: StudioSession):
    """Phase 54H — build the ONE read-only Narrative Adapter for this session from the resolved
    schema (measure + dimension column names, entity tables), honouring the ``EKL_NARRATIVE_ADAPTER``
    flag. With the flag OFF (default) ``narrative_adapter_for`` returns an inert disabled adapter
    without even building a Business Context — zero cost, byte-identical runtime. Never fatal: any
    error degrades to a permanently-inert adapter, so a consumer guarding on ``is_available`` sees
    today's behaviour exactly."""
    try:
        from enterprise_knowledge.context import narrative_adapter_for
        model = default_engine.get_bundle(session.config).model
        columns = [m.name for m in model.all_measures()] + [d.name for d in model.all_dimensions()]
        tables = [e.name for e in model.entities]
        return narrative_adapter_for(columns, tables=tables, org="generic")
    except Exception:
        try:
            from enterprise_knowledge.context import disabled_adapter
            return disabled_adapter()
        except Exception:
            return None


def _session_adapter(session: StudioSession):
    """Return the session's single Narrative Adapter, building it exactly once and caching it so the
    SAME read-only instance is propagated to every wired consumer (Narrative, Decision, StoryPlan,
    Dashboard, Memo). The domain resolves from the session's schema, which is stable across turns, so
    caching is correct. ``narrative_adapter_for`` never returns ``None`` (it returns a disabled
    adapter when off), so a cached ``None`` unambiguously means 'not built yet'."""
    cached = getattr(session, "narrative_adapter", None)
    if cached is not None:
        return cached
    adapter = _build_session_adapter(session)
    try:
        session.narrative_adapter = adapter
    except Exception:
        pass
    return adapter


def _session_explainability(session: StudioSession):
    """Phase 54I — the ONE unified Explainability object for this session, built once from the SAME
    session adapter and cached, so every surface references the same provenance object. Inert when
    the adapter is unavailable (flag off / low-confidence) → nothing is stamped → byte-identical.
    ``build_explainability`` never returns ``None`` (it returns an inert object), so a cached ``None``
    means 'not built yet'."""
    cached = getattr(session, "explainability", None)
    if cached is not None:
        return cached
    try:
        from explainability import build_explainability
        ex = build_explainability(_session_adapter(session))
    except Exception:
        ex = None
    try:
        session.explainability = ex
    except Exception:
        pass
    return ex


def _stamp_explainability(schema: dict, session: StudioSession) -> None:
    """Attach the ONE unified provenance object to a surface (additive; read-only). No-op — hence
    byte-identical — when the adapter is unavailable (the object is inert). All surfaces reference
    the same session Explainability object; the stamped dict is its serialisation."""
    if not isinstance(schema, dict):
        return
    ex = _session_explainability(session)
    if ex is not None and getattr(ex, "available", False):
        schema["explainability"] = ex.to_dict()


def _stamp_explainability_all(session: StudioSession, created: list) -> None:
    """Re-stamp the pristine unified provenance on every package surface as the FINAL additive step —
    after the governance gate / narrator / render-cleanup have finished mutating the schemas — so the
    provenance block is the exact, unmutated serialisation of the one shared Explainability object.
    Inert-off → no-op → byte-identical. Never fatal."""
    for a in created:
        try:
            _stamp_explainability(session.schemas.get(a.id), session)
        except Exception:
            pass


def _generate(session: StudioSession, canonical: CanonicalExecutiveAnalysis | None = None
              ) -> StudioArtifact:
    """Build one surface schema from the canonical analysis.

    Phase 59A: takes a CanonicalExecutiveAnalysis so all surfaces in a request share the
    SAME bundle, plan, forecasts, findings and ranking. No independent intelligence is
    re-derived here; _generate is a pure schema assembler that reads from `canonical`.
    """
    from studio_session.persistence import (  # noqa: PLC0415
        persist_and_register_memo as _persist_and_register_memo,
        persist_and_register_presentation as _persist_and_register_presentation,
    )
    from query_dashboard import build_query_dashboard
    from query_presentation import build_query_presentation
    from query_presentation.metadata_adapter import build_frame_and_metadata
    from schema_assembler.memo_builder import build_executive_memo

    p = session.working_plan
    cfg = session.config
    turn = len(session.turns)

    # Phase 59A: all intelligence comes from the canonical analysis; _generate never
    # re-derives its own bundle, plan, findings or ranking.
    if canonical is None:
        # Defensive fallback only — this path should not be reached in normal operation.
        canonical = CanonicalExecutiveAnalysis()

    bundle = canonical.bundle
    plan = canonical.plan
    forecasts = canonical.forecasts or {}
    fb = canonical.findings
    ranking = canonical.ranking

    # Keep session state in sync (used by consistency gates and later turns).
    if bundle is not None:
        session.analytics_bundle = bundle
    if plan is not None:
        session.analysis_plan = plan

    # Phase 54H: the ONE session Narrative Adapter (built once, cached) — read-only, flag-gated.
    adapter = _session_adapter(session)

    if p.surface == "dashboard":
        dash_params = dict(theme=p.theme, verbosity=p.verbosity, time_grain=p.time_grain,
                           focus_measures=p.focus_measures, focus_dimensions=p.focus_dimensions,
                           prompt=p.prompt or None)
        schema = build_query_dashboard(cfg, forecasts=forecasts, fb=fb, ranking=ranking,
                                       bundle=bundle, plan=plan, adapter=adapter,
                                       metric=canonical.metric, **dash_params)
        try:
            from api.dashboard import register_semantic_dashboard  # noqa: PLC0415
            register_semantic_dashboard(schema, cfg, dash_params)
        except Exception:
            pass  # non-fatal in test environments without FastAPI runtime
        art = StudioArtifact(kind="dashboard", id=schema["dashboardId"],
                             route=f"/dashboard/{schema['dashboardId']}",
                             title=schema.get("title", "Dashboard"), created_turn=turn)
    elif p.surface == "memo":
        df, metadata, archetype_id = build_frame_and_metadata(
            cfg, time_grain=p.time_grain,
            focus_measures=p.focus_measures, focus_dimensions=p.focus_dimensions)
        schema = build_executive_memo(
            df, metadata, str(metadata.dataset_id or "semantic"),
            verbosity=p.verbosity, theme=p.theme, focus_columns=p.focus_measures,
            archetype_override=p.archetype or archetype_id,
            bundle=bundle, plan=plan, adapter=adapter, metric=canonical.metric)
        _persist_and_register_memo(schema)
        art = StudioArtifact(kind="memo", id=schema["memoId"],
                             route=f"/memo/{schema['memoId']}",
                             title=schema.get("title", "Memo"), created_turn=turn)
    else:
        # Phase 59A: presentation now receives the adapter so business context is wired.
        # Previously adapter was omitted here (gap fixed in Phase 59A).
        schema = build_query_presentation(cfg, verbosity=p.verbosity, theme=p.theme,
                                          archetype_override=p.archetype, time_grain=p.time_grain,
                                          focus_measures=p.focus_measures,
                                          focus_dimensions=p.focus_dimensions,
                                          bundle=bundle, plan=plan, adapter=adapter,
                                          metric=canonical.metric)
        _persist_and_register_presentation(schema)
        art = StudioArtifact(kind="presentation", id=schema["presentationId"],
                             route=f"/presentation/{schema['presentationId']}",
                             title=schema.get("title", "Presentation"), created_turn=turn)

    # Phase 30.6: stamp the shared identity so cross-dataset contamination is detectable.
    if bundle is not None:
        schema["bundleId"] = getattr(bundle, "bundle_id", None)
        schema["datasetId"] = getattr(bundle, "dataset_id", None) or schema.get("datasetId")

    # Phase 54I: stamp the ONE unified Explainability object (additive; inert-off → byte-identical).
    _stamp_explainability(schema, session)

    session.schemas[art.id] = schema
    session.overrides[art.id] = []
    return art


# ── consistency / contamination checks ──────────────────────────────────────────────

def _verify_no_contamination(session: StudioSession, created: list) -> dict:
    """Assert every surface in a package shares one dataset_id + bundle_id (Phase 30.6).

    Returns an audit record (also stamped on the dashboard schema as ``crossDatasetAudit``). A
    mismatch is logged loudly and recorded — it means an artifact from a different dataset/bundle
    leaked into the package (the failure class this phase eliminates)."""
    rows, datasets, bundles = [], set(), set()
    for art in created:
        sch = session.schemas.get(art.id, {}) or {}
        did, bid = sch.get("datasetId"), sch.get("bundleId")
        datasets.add(did)
        bundles.add(bid)
        rows.append({"artifact_id": art.id, "kind": art.kind, "datasetId": did, "bundleId": bid})
    consistent = len(datasets) <= 1 and len(bundles) <= 1
    audit = {"consistent": consistent, "datasets": sorted(str(d) for d in datasets),
             "bundles": sorted(str(b) for b in bundles), "artifacts": rows}
    if not consistent:
        import logging
        logging.getLogger(__name__).error(
            "Cross-dataset contamination in package: datasets=%s bundles=%s", datasets, bundles)
    dash = next((a for a in created if a.kind == "dashboard"), None)
    if dash is not None and dash.id in session.schemas:
        session.schemas[dash.id]["crossDatasetAudit"] = audit
    return audit


def _run_governance_gate(session: StudioSession, created: list) -> dict:
    """The single uniform governance gate (dataset- and archetype-agnostic). Runs conformance,
    traceability, the canonical fact gate, and FAIL-CLOSED quarantine over every surface; stamps
    the verdict + TrustReport. Never fatal — on error the gate itself quarantines."""
    ctx = getattr(session, "reconcile_ctx", None) or {}
    by_kind = {a.kind: session.schemas.get(a.id, {}) or {} for a in created}
    dash = next((a for a in created if a.kind == "dashboard"), None)
    try:
        from governance_gate import enforce_governance
    except ImportError:
        return {}
    ld = (by_kind.get("dashboard") or {}).get("leadershipDecision") or {}
    insufficient = ld.get("sufficient") is False
    no_time = False
    try:
        model = default_engine.get_bundle(session.config).model
        no_time = primary_time_dimension(model) is None
    except Exception:
        pass
    verdict = enforce_governance(
        by_kind, authority=ctx.get("authority"), metric=ctx.get("metric", "Revenue"),
        no_time=no_time, insufficient=insufficient)
    if dash is not None and dash.id in session.schemas:
        d = session.schemas[dash.id]
        d["governanceVerdict"] = verdict.to_dict()
        if verdict.quarantined:
            d["consistencyFailure"] = {"blocked": True, "reason": verdict.reason,
                                       "surface_consistency_score": verdict.consistency_score}
    return verdict.to_dict()


def _verify_fact_consistency(session: StudioSession, created: list) -> dict:
    """Phase 34.5: ENFORCE cross-surface consistency, not merely detect it."""
    try:
        from fact_registry import enforce_package
    except ImportError:
        return {}
    by_kind = {a.kind: session.schemas.get(a.id, {}) or {} for a in created}
    result = enforce_package(
        dashboard=by_kind.get("dashboard"),
        presentation=by_kind.get("presentation"),
        memo=by_kind.get("memo"),
        hard_block=True)
    payload = result.report.to_dict()
    if result.changes:
        import logging
        logging.getLogger(__name__).info(
            "Phase 34.5 rewrote %d surface(s) for consistency: %s",
            len(result.changes), {k: len(v) for k, v in result.changes.items()})
    if result.failure is not None:
        import logging
        logging.getLogger(__name__).error(
            "Phase 34.5 UNRESOLVED critical contradiction(s): %s", result.failure.reason)
    dash = next((a for a in created if a.kind == "dashboard"), None)
    if dash is not None and dash.id in session.schemas:
        session.schemas[dash.id]["trustReport"] = payload
        if result.changes:
            session.schemas[dash.id]["consistencyRewrites"] = result.changes
        if result.failure is not None:
            session.schemas[dash.id]["consistencyFailure"] = result.failure.to_dict()
    return payload


# ── story thesis + narrator + cleanup ─────────────────────────────────────────────────

_THESIS_LEAD = {"dashboard": "whatIsHappening", "memo": "whyItMatters",
                "presentation": "whatToDo"}


def _stamp_story_thesis(session: StudioSession, created: list) -> None:
    """Phase 45 — stamp the one canonical executive thesis onto every surface, each with its
    role-lead (dashboard='what is happening', memo='why it matters', presentation='what to do').
    Runs AFTER the gate so the shared spine survives. Same headline + consequence everywhere
    (Rules 3-4); only the lead differs. Never fatal."""
    td = getattr(session, "story_thesis", None)
    if not isinstance(td, dict):
        return
    for a in created:
        sch = session.schemas.get(a.id)
        if isinstance(sch, dict):
            sch["storyThesis"] = {**td, "lead": _THESIS_LEAD.get(a.kind, "whatIsHappening")}


def _narrate_surfaces(session: StudioSession, created: list) -> None:
    """Phase 45C — re-voice the governed prose on every surface through the Executive Narrator.

    Changes WORDING only: strips BI clichés, varies cadence, threads natural connectives. It is
    number- and entity-safe (every governed figure survives verbatim) and deterministic, so the
    shared thesis stays identical across the three artifacts. Never fatal."""
    try:
        from executive_narrator import NarrationContext, revoice_block, revoice_line
    except Exception:
        return

    def _kpis(sch: dict) -> tuple[str, ...]:
        names: list[str] = []
        for m in (sch.get("metrics") or []):
            if isinstance(m, dict) and m.get("label"):
                names.append(str(m["label"]))
        for w in (sch.get("widgets") or []):
            if isinstance(w, dict) and w.get("type") == "kpi" and w.get("title"):
                names.append(str(w["title"]))
        return tuple(dict.fromkeys(names))[:8]

    for a in created:
        sch = session.schemas.get(a.id)
        if not isinstance(sch, dict):
            continue
        try:
            th0 = sch.get("storyThesis") if isinstance(sch.get("storyThesis"), dict) else {}
            headline = th0.get("headline") or sch.get("title")
            ctx = NarrationContext(headline=headline, kpi_names=_kpis(sch), surface=a.kind)

            if a.kind == "memo":
                if isinstance(sch.get("summary"), str):
                    sch["summary"] = revoice_line(sch["summary"], ctx)
                for s in (sch.get("sections") or []):
                    ps = s.get("paragraphs") if isinstance(s, dict) else None
                    if isinstance(ps, list) and ps:
                        s["paragraphs"] = revoice_block(
                            [p for p in ps if isinstance(p, str)], ctx, dedupe=False)
                if isinstance(sch.get("outlook"), str):
                    sch["outlook"] = revoice_line(sch["outlook"], ctx)

            elif a.kind == "dashboard":
                es = sch.get("executiveSummary")
                if isinstance(es, dict) and isinstance(es.get("summary"), str):
                    es["summary"] = revoice_line(es["summary"], ctx)
                # Phase 61A — dashboard insight cards (commentary text on insight widgets).
                for w in (sch.get("widgets") or []):
                    if isinstance(w, dict) and w.get("type") == "insight" and isinstance(w.get("text"), str):
                        w["text"] = revoice_line(w["text"], ctx)
                # Phase 61A — forecast commentary (wording only; numbers preserved verbatim).
                fn = sch.get("forecastNarrative")
                if isinstance(fn, dict):
                    for key in ("baseCase", "bestCase", "worstCase"):
                        if isinstance(fn.get(key), str):
                            fn[key] = revoice_line(fn[key], ctx)
                # Phase 61A — executive insight commentary (observation / driver wording).
                for ins in (sch.get("executiveInsights") or []):
                    if isinstance(ins, dict):
                        for key in ("observation", "driver", "opportunity", "risk"):
                            if isinstance(ins.get(key), str):
                                ins[key] = revoice_line(ins[key], ctx)
                # Phase 61A — recommendation wording (rationale / expected impact only; the leading
                # action verb IS the governed decision, so `action` is left untouched).
                for rec in (sch.get("recommendations") or []):
                    if isinstance(rec, dict):
                        for key in ("rationale", "expected_impact"):
                            if isinstance(rec.get(key), str):
                                rec[key] = revoice_line(rec[key], ctx)

            elif a.kind == "presentation":
                # Phase 61A — presentation commentary: slide subtitles + narrative/insight body.
                # Decision Intelligence slide internals (leadershipDecision, outcomeScenarios,
                # executionRoadmap) are governed content and are intentionally NOT re-voiced.
                for sl in (sch.get("slides") or []):
                    if not isinstance(sl, dict):
                        continue
                    if isinstance(sl.get("subtitle"), str):
                        sl["subtitle"] = revoice_line(sl["subtitle"], ctx)
                    if sl.get("type") == "narrative" and isinstance(sl.get("text"), str):
                        sl["text"] = revoice_line(sl["text"], ctx)
                    if sl.get("type") == "insight":
                        for it in (sl.get("insights") or []):
                            if isinstance(it, dict) and isinstance(it.get("text"), str):
                                it["text"] = revoice_line(it["text"], ctx)

            th = sch.get("storyThesis")
            if isinstance(th, dict):
                for key in ("whatIsHappening", "whyItMatters", "whatToDo", "businessConsequence"):
                    if isinstance(th.get(key), str):
                        th[key] = revoice_line(th[key], ctx)
                sit = th.get("situation")
                if isinstance(sit, dict) and isinstance(sit.get("currentState"), str):
                    sit["currentState"] = revoice_line(sit["currentState"], ctx)
        except Exception:
            continue


def _final_render_cleanup(session: StudioSession, created: list) -> None:
    """Last-mile, render-only hygiene over every surface in the package: drop blank /
    number-only list items everywhere. Idempotent and never fatal."""
    try:
        from governance_gate.gate import _strip_blank_bullets
    except Exception:
        return
    for a in created:
        sch = session.schemas.get(a.id)
        if isinstance(sch, dict):
            try:
                _strip_blank_bullets(sch)
            except Exception:
                pass


def _repersist_gated(session: StudioSession, created: list) -> None:
    """Write the FINAL (gated) schema of every surface back to disk + registry so the persisted
    copy matches the live-served one. Never fatal."""
    for a in created:
        sch = session.schemas.get(a.id)
        if not isinstance(sch, dict):
            continue
        try:
            if a.kind == "dashboard":
                from api.dashboard import _REGISTRY, _save_dashboard
                _REGISTRY[a.id] = sch
                _save_dashboard(a.id, sch)
            elif a.kind == "presentation":
                from api.generate import _persist_and_register_presentation
                _persist_and_register_presentation(sch)
            elif a.kind == "memo":
                from api.studio import _persist_and_register_memo
                _persist_and_register_memo(sch)
        except Exception:
            pass


# ── metric helpers ────────────────────────────────────────────────────────────────────

def _semantic_ranking(config):
    """Metric-Intelligence ranking from the SEMANTIC bundle, which carries model+catalog.

    The AnalyticsBundle (intelligence_layer) does NOT expose .model/.catalog, so the ranking
    must be sourced from the engine's semantic bundle. Never fatal."""
    try:
        from metric_intelligence import build_metric_ranking
        sem = default_engine.get_bundle(config)
        return build_metric_ranking(sem.model, sem.catalog)
    except Exception:
        return None


_HEADLINE_TIE_MARGIN = 0.15    # RC1 D-02: candidates within 15% of the top score count as "tied"
_HEADLINE_DELTA_NEUTRAL = 0.5  # RC1 D-02: |delta_pct| below this counts as "flat", never a conflict


def _delta_sign(bundle, name: str) -> int:
    figures = getattr(bundle, "figures", None)
    fig = figures.get(name) if figures is not None else None
    delta = getattr(fig, "delta_pct", None) if fig is not None else None
    if delta is None:
        return 0
    if delta > _HEADLINE_DELTA_NEUTRAL:
        return 1
    if delta < -_HEADLINE_DELTA_NEUTRAL:
        return -1
    return 0


def _direction_conflicts(bundle, default_name: str, candidate_name: str) -> bool:
    """True when swapping the headline from ``default_name`` to ``candidate_name`` would flip a
    materially positive move to a materially negative one (or vice-versa).

    The executive briefing's opening sentence (``analysis_planner/briefing.py``) is composed by a
    completely independent system — Phase 27's evidence-ranked ``prioritized_insights`` — which
    this tie-break does not and should not touch. When two headline candidates are tied AND move
    in opposite directions, swapping which one is "the headline" can make the briefing's sentence
    (built around the other one) read as contradicting the newly-chosen headline KPI's own
    direction. Restricting the override to same-direction (or flat) ties keeps the fix's benefit
    (surfacing an authored KPI instead of a raw/unauthored one) while never creating that class of
    cross-artifact contradiction. Returns ``False`` (no conflict — override allowed) when either
    delta is unavailable, since there's nothing to contradict."""
    d_sign = _delta_sign(bundle, default_name)
    c_sign = _delta_sign(bundle, candidate_name)
    return d_sign != 0 and c_sign != 0 and d_sign != c_sign


def _ekl_preferred_headline(candidates, adapter, bundle=None) -> str | None:
    """Among ranked candidates (best-first), when the leaders sit within
    ``_HEADLINE_TIE_MARGIN`` of the top score, prefer whichever one resolves to an authored EKL
    KPI over a purely statistical winner (RC1 D-02 — previously ``_headline_from_ranking`` had no
    EKL awareness at all, so e.g. HPCL Marketing's headline defaulted to the raw cost input
    "Ad Spend" while the pack's rich authored reasoning for `marketing_roi`/`return_on_ad_spend`
    never got a chance to enrich anything). Returns ``None`` (no override) when there is no
    available adapter, no genuine tie among the leaders, none of the tied candidates resolve, or
    every resolving candidate's direction conflicts with the default pick's (see
    :func:`_direction_conflicts`) — so a dataset with no matching pack, one clear statistical
    winner, or a tie whose swap would contradict the briefing is completely unaffected."""
    if not candidates or adapter is None or not getattr(adapter, "is_available", False):
        return None
    top_score = candidates[0].importance_score
    if top_score <= 0:
        return None
    tied = [p for p in candidates if p.importance_score >= top_score * (1 - _HEADLINE_TIE_MARGIN)]
    if len(tied) < 2:
        return None
    try:
        from narrative_enrichment import resolves_to_authored_kpi
    except Exception:
        return None
    default_name = candidates[0].name
    for p in tied:
        if not resolves_to_authored_kpi(p.name, adapter):
            continue
        if _direction_conflicts(bundle, default_name, p.name):
            continue
        return p.name
    return None


def _hierarchy_preferred_headline(all_profiles, default_name, adapter, bundle=None,
                                  evidence_coverage=None) -> str | None:
    """Phase 67A Ruleset 1/5 — any non-Business/Executive-classed metric (Record Count, row IDs,
    Payroll Cost…) must never be the headline while a Business or Executive-classed candidate
    exists ANYWHERE in the ranking, not just within RC1 D-02's tie margin (see
    :mod:`executive_metric_intelligence.headline` for why that gap matters — Phase 66B found
    Record Count winning outright, no tie, on 6/11 domains; the phase's own mission statement names
    Payroll Cost as a co-equal example). Non-fatal: any failure degrades to ``None`` (old behavior
    stands). ``evidence_coverage`` — Production Integration sprint (Decision C): the wide,
    ~25-candidate Evidence Coverage side channel, threaded through to
    :func:`executive_metric_intelligence.hierarchy_preferred_headline`'s scoring; ``None`` (the
    default) reproduces pre-integration behavior exactly."""
    try:
        from executive_metric_intelligence import hierarchy_preferred_headline
        return hierarchy_preferred_headline(all_profiles, default_name, adapter, bundle,
                                            direction_conflicts=_direction_conflicts,
                                            evidence_coverage=evidence_coverage)
    except Exception:
        return None


def _headline_from_ranking(ranking, bundle=None, *, adapter=None, evidence_coverage=None) -> str | None:
    """Strategic headline measure from a ranking; falls back to the bundle's lead forecast metric.

    Phase 67A (Ruleset 1/5): before any tie-break, a Structural/Technical winner is replaced by
    the best available Business/Executive candidate in the FULL ranking (see
    :func:`_hierarchy_preferred_headline`) — a stronger, non-tie-conditioned guarantee than RC1's
    D-02 fix. No-op (returns the untouched pick) when the default is already Business/Executive or
    no better candidate exists anywhere.

    RC1 (D-02 fix): when the leading candidates are within a small margin of each other, or no
    candidate reaches tier 1 at all, prefer one that resolves to an authored EKL KPI (see
    :func:`_ekl_preferred_headline`) before falling back to the prior pure-statistical pick —
    byte-identical to the old behavior whenever ``adapter`` is ``None``/unavailable, there is no
    genuine tie, or the only resolving candidates move in a conflicting direction.

    ``evidence_coverage`` — see :func:`_hierarchy_preferred_headline`; ``None`` reproduces
    pre-integration behavior exactly (every existing caller that doesn't pass it, e.g. ``qa_engine``,
    is unaffected by this parameter's addition)."""
    if ranking is not None:
        strat = sorted((p for p in ranking.profiles if p.tier == 1),
                       key=lambda p: (-p.importance_score, p.name))
        if strat:
            default = strat[0].name
            hier = _hierarchy_preferred_headline(ranking.profiles, default, adapter, bundle,
                                                 evidence_coverage=evidence_coverage)
            if hier:
                return hier
            return _ekl_preferred_headline(strat, adapter, bundle) or default
        all_ranked = sorted(ranking.profiles, key=lambda p: (-p.importance_score, p.tier, p.name))
        if all_ranked:
            default = all_ranked[0].name
            hier = _hierarchy_preferred_headline(ranking.profiles, default, adapter, bundle,
                                                 evidence_coverage=evidence_coverage)
            if hier:
                return hier
            return _ekl_preferred_headline(all_ranked, adapter, bundle) or default
        names = ranking.ranked_names()
        if names:
            return names[0]
    figs = getattr(bundle, "figures", None)
    return getattr(figs, "lead_forecast_metric", None)


def _resolve_domain_for_plan(session, adapter) -> str | None:
    """v1.2 Task 2 — best-effort domain signal for execution-plan phrasing. Prefers
    semantic_enrichment's own domain detection (always-on by default, ``EKL_INTEGRATION``) over
    the EKL Narrative Adapter (gated by ``EKL_NARRATIVE_ADAPTER``, off by default) — same
    dual-source pattern as ``semantic_enrichment.narrative_ground.ground_narrative``, since the
    adapter alone is often unavailable in this environment's default configuration."""
    try:
        enrichment = default_engine.get_bundle(session.config).model.enrichment
        if enrichment and enrichment.get("isConfident") and enrichment.get("domain"):
            return enrichment["domain"]
    except Exception:
        pass
    try:
        from executive_narrative.domain_language import domain_from_adapter
        return domain_from_adapter(adapter)
    except Exception:
        return None


def _headline_measure(bundle) -> str | None:
    """The strategic headline measure (Revenue) via Metric Intelligence."""
    model = getattr(bundle, "model", None)
    catalog = getattr(bundle, "catalog", None)
    if model is not None and catalog is not None:
        from metric_intelligence import build_metric_ranking
        return _headline_from_ranking(build_metric_ranking(model, catalog), bundle)
    return _headline_from_ranking(None, bundle)


def _studio_forecasts(cfg, time_grain):
    """Compute server-side forecasts for a conversational turn. Never fatal."""
    import asyncio
    from query_dashboard.forecast_enrich import forecasts_for
    try:
        return asyncio.run(forecasts_for(cfg, time_grain=time_grain))
    except Exception:
        return {}


# ── question answering ────────────────────────────────────────────────────────────────

def _answer(text: str, session: StudioSession, bundle) -> str:
    fb = derive_findings(session.config)
    focus = resolve_semantic_focus(text, bundle.model, bundle.catalog)
    findings = fb.findings
    if focus.measures:
        findings = [f for f in fb.findings if f.column in focus.measures] or fb.findings
    top = findings[:2]
    if not top:
        return "I don't see a strong signal there yet — try generating a surface first."
    return " ".join(f.detail for f in top)


def _focus_phrase(plan: WorkingPlan) -> str:
    bits: list[str] = []
    if plan.focus_measures:
        bits.append(", ".join(plan.focus_measures))
    if plan.focus_dimensions:
        bits.append("by " + ", ".join(plan.focus_dimensions))
    return (" on " + " ".join(bits)) if bits else ""
