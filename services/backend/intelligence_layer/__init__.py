"""
Phase 28 — Intelligence Integration Layer.

The single place a generation request turns into intelligence. It produces, ONCE per
request, the artifacts every surface must share:

    RequestIntelligence { plan, bundle, findings, ranking, forecasts, model, catalog }

  - findings/archetype/polarity  ← semantic_cognition_adapter.derive_findings  (Phase 20.5)
  - ranking                      ← metric_intelligence.build_metric_ranking     (Phase 22)
  - forecasts                    ← ForecastOrchestrator via forecasts_for        (Phase 26 S1)
  - bundle                       ← enterprise_narrative.build_analytics_bundle   (Phase 26 S4)
  - plan                         ← analysis_planner.build_analysis_plan          (Phase 27)

This module creates NO analytics of its own — it orchestrates the engines that already
exist so that dashboard, presentation, and memo all consume the same plan, the same bundle,
and the same forecast. One analysis, three format adaptations. This is the layer that kills
the "every artifact re-derives its own intelligence" duplication Phase 28 targets.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from analysis_planner import build_analysis_plan
from enterprise_narrative import build_analytics_bundle

from .figures import (
    Figure,
    FigureRegistry,
    ManifestEntry,
    build_figure_registry,
    manifest_for,
    render_figure,
    stamp_rendered_figures,
)


@dataclass
class RequestIntelligence:
    """Everything a builder needs, computed once and shared across surfaces."""
    plan: Any            # analysis_planner.AnalysisPlan
    bundle: Any          # enterprise_narrative.AnalyticsBundle
    findings: Any        # semantic_cognition_adapter.FindingBundle (fb)
    ranking: Any         # metric_intelligence.MetricRanking
    forecasts: dict      # dict[measure, ForecastResult] — the ONE forecast for every artifact
    model: Any           # semantic_model.SemanticModel
    catalog: Any         # metric catalog
    figures: Any = None  # FigureRegistry — canonical board figures (Phase 29A)
    drivers: list = field(default_factory=list)   # list[Driver] — causal contribution-to-change (Phase 29B.1)
    risks: list = field(default_factory=list)     # list[Risk] — evidence-backed threats to future perf (Phase 29B.2)
    recommendations_v2: list = field(default_factory=list)  # list[Recommendation] — forecast-aware actions (Phase 29B.3)
    # Evidence Coverage Sprint — additive, wider-candidate-set forecast/driver/risk/recommendation
    # evidence (see evidence_coverage/engine.py). NOT read by ranking or any renderer; a future
    # sprint decides whether/how to consume it. None when generation failed or was skipped.
    evidence_coverage: Any = None


def assemble_intelligence(
    model,
    catalog,
    findings,
    ranking,
    forecasts: dict,
    *,
    polarity=None,
    archetype: str | None = None,
    prompt: str | None = None,
    controls=None,
    source_name: str = "",
    values: dict | None = None,
    drivers: list | None = None,
    dataset_id: str = "",
    adapter=None,
) -> RequestIntelligence:
    """Pure assembly: pre-computed inputs → one bundle + one plan. No I/O.

    Used by both the async semantic path (build_semantic_intelligence) and the studio PACKAGE
    path, so there is exactly one bundle/plan construction in the whole system.

    ``adapter`` — an optional Phase 54B Narrative Adapter (feature-flagged; default ``None``,
    threaded through since Phase 65A). Passed straight to the risk and recommendation engines
    so every domain's risks/recommendations get the same additive business-context enrichment
    Decision Intelligence already receives; omitted/disabled → byte-identical output.
    """
    archetype_id = archetype or getattr(findings, "archetype", None) or "steady_state"
    control_archetype = controls is not None and getattr(controls, "archetype", None)
    if control_archetype:
        archetype_id = controls.archetype

    finding_list = getattr(findings, "findings", findings) or []
    polarity = polarity if polarity is not None else getattr(findings, "polarity", None)

    # Phase 29A.1: canonical board figures — computed ONCE, read by every surface by id.
    registry = build_figure_registry(finding_list, forecasts, ranking, values=values, adapter=adapter)

    # Phase 29A.5: growth-magnitude-aware archetype. A strategic metric growing materially YoY AND
    # forecast — with negatives not dominant — cannot be neutral/steady_state. The polarity guard is
    # PRESERVED (a negative-dominant verdict is never promoted); only neutral/steady is lifted.
    if not control_archetype:
        archetype_id = _growth_magnitude_archetype(
            archetype_id, registry, ranking, polarity, finding_list)

    bundle = build_analytics_bundle(
        finding_list,
        archetype_id,
        forecasts=forecasts,
        ranking=ranking,
        polarity_assessment=polarity,
        source_name=source_name or getattr(model, "name", ""),
    )
    bundle.figures = registry
    # Phase 30.6: stamp the canonical dataset identity so every surface built from this bundle
    # shares it (cross-dataset contamination becomes detectable). bundle_id is auto-assigned.
    bundle.dataset_id = dataset_id or source_name or getattr(model, "name", "")
    # Phase 29B.1: causal drivers (contribution-to-change). Created here, consumed later.
    bundle.drivers = drivers or []
    # Phase 29B.2: evidence-backed risks to future performance — derived from the figures,
    # drivers and forecasts already on the bundle. Pure (no I/O); [] when nothing material.
    risks = _safe_build_risks(bundle, ranking=ranking, polarity=polarity, adapter=adapter)
    bundle.risks = risks
    # Phase 29B.3: forecast-aware recommendations — what leadership should do, derived from the
    # drivers, risks and forecasts now on the bundle. Pure (no I/O); [] when nothing material.
    recommendations_v2 = _safe_build_recommendations(bundle, ranking=ranking, adapter=adapter)
    bundle.recommendations_v2 = recommendations_v2
    # Phase 30: the single analytic record per metric — a read-only VIEW over the one
    # ForecastResult + figures + drivers/risks/recs. Every surface renders this; none recomputes.
    bundle.artifacts = _safe_build_artifacts(bundle)
    # Phase 31: the InsightGraph — one authoritative narrative (signals/relationships/opportunities
    # + meaning-first summary + depth audit) interpreted ONCE over the bundle, consumed by every surface.
    bundle.insight_graph = _safe_build_insight_graph(bundle, ranking)

    plan = build_analysis_plan(prompt, bundle, model, ranking=ranking, controls=controls,
                               adapter=adapter)
    return RequestIntelligence(
        plan=plan, bundle=bundle, findings=findings, ranking=ranking,
        forecasts=forecasts, model=model, catalog=catalog, figures=registry,
        drivers=drivers or [], risks=risks, recommendations_v2=recommendations_v2,
    )


def _safe_build_artifacts(bundle) -> dict:
    """Artifact assembly is a pure view — non-fatal if anything is malformed."""
    try:
        from analytic_artifact import build_artifacts
        return build_artifacts(bundle)
    except Exception:
        return {}


def _safe_build_insight_graph(bundle, ranking):
    """InsightGraph assembly is pure interpretation — non-fatal."""
    try:
        from insight_graph import build_insight_graph
        return build_insight_graph(bundle, ranking)
    except Exception:
        return None


def _safe_build_risks(bundle, **kw) -> list:
    """Risk derivation is non-fatal — a hiccup must never sink the generation."""
    try:
        from risk_engine import risks_from_bundle
        return risks_from_bundle(bundle, **kw)
    except Exception:
        return []


def _safe_build_recommendations(bundle, **kw) -> list:
    """Recommendation derivation is non-fatal — a hiccup must never sink the generation."""
    try:
        from recommendation_engine import recommendations_from_bundle
        return recommendations_from_bundle(bundle, **kw)
    except Exception:
        return []


async def build_semantic_intelligence(
    config,
    *,
    prompt: str | None = None,
    controls=None,
    time_grain: str = "month",
    adapter=None,
) -> RequestIntelligence:
    """Build the full RequestIntelligence for a connected source (the semantic path).

    Runs the existing engines once: model load → findings → ranking → forecast → bundle → plan.
    The forecast is computed a SINGLE time here (ForecastOrchestrator) and shared by every
    artifact, so dashboard/presentation/memo forecasts are identical by construction (S5).

    ``adapter`` — an optional Phase 54B Narrative Adapter (default ``None``; Phase 65A), forwarded
    to :func:`assemble_intelligence` so risks/recommendations receive the same additive business
    enrichment already wired into Decision Intelligence.
    """
    from metric_intelligence import build_metric_ranking
    from query_dashboard.forecast_enrich import forecasts_for
    from runtime_query_engine import default_engine
    from semantic_cognition_adapter import derive_findings

    eng = default_engine.get_bundle(config)
    model, catalog = eng.model, eng.catalog
    fb = derive_findings(config, time_grain=time_grain)
    ranking = build_metric_ranking(model, catalog)
    forecasts = await forecasts_for(config, time_grain=time_grain)

    # Phase 29A.1: the canonical current TOTAL per board metric — ONE query, reused by every
    # surface so the KPI value is identical everywhere (no per-surface re-aggregation).
    metric_names = {getattr(f, "column", None) for f in (fb.findings or [])} | set(forecasts or {})
    values = _canonical_values(config, [m for m in metric_names if m])

    # Phase 29B.1: causal drivers — why the lead strategic metric changed (contribution-to-change).
    registry = build_figure_registry(fb.findings or [], forecasts, ranking, values=values, adapter=adapter)
    drivers = _safe_build_drivers(config, registry=registry, ranking=ranking, model=model,
                                  findings=fb.findings)

    intel = assemble_intelligence(
        model, catalog, fb, ranking, forecasts,
        polarity=getattr(fb, "polarity", None),
        archetype=getattr(fb, "archetype", None),
        prompt=prompt, controls=controls, source_name=getattr(model, "name", ""),
        values=values, drivers=drivers, dataset_id=dataset_key(config), adapter=adapter,
    )
    # Evidence Coverage Sprint — additive, wider-candidate-set evidence (see evidence_coverage/
    # engine.py). Computed AFTER assemble_intelligence so it can reuse the fully-built bundle
    # (figures/drivers already on it) without changing assemble_intelligence's own signature or
    # sync/async shape (it is also called from the studio PACKAGE path, which does not await this).
    # Never fatal, never touches `intel`'s other fields.
    intel.evidence_coverage = await _safe_build_evidence_coverage(
        config, ranking=ranking, bundle=intel.bundle, model=model, findings=fb.findings,
        adapter=adapter, polarity=getattr(fb, "polarity", None), time_grain=time_grain)
    return intel


def dataset_key(config) -> str:
    """A stable, unique identity for a connected source — the FULL path/connection, not just a
    display name (two files sharing a basename are different datasets). Phase 30.6."""
    kind = getattr(getattr(config, "kind", None), "value", getattr(config, "kind", "")) or ""
    for attr in ("file_path", "database", "dsn", "url", "table", "schema_name"):
        v = getattr(config, attr, None)
        if v:
            return f"{kind}:{v}"
    return f"{kind}:{getattr(config, 'name', '') or ''}"


def _safe_build_drivers(config, **kw) -> list:
    """Driver computation is non-fatal — a runtime hiccup must never sink the generation."""
    try:
        from driver_engine import build_drivers
        return build_drivers(config, **kw)
    except Exception:
        return []


async def _safe_build_evidence_coverage(config, **kw):
    """Evidence Coverage Sprint — non-fatal, additive. A hiccup here must never sink generation
    or affect anything else `intel` carries."""
    try:
        from evidence_coverage import build_evidence_coverage
        return await build_evidence_coverage(config, **kw)
    except Exception:
        return None


def _canonical_values(config, metrics: list[str]) -> dict:
    """The canonical period total per measure via the semantic runtime — one batched query.
    Each measure is queried defensively (a measure the engine refuses must not sink the rest)."""
    from query_planner import QuerySpec
    from runtime_query_engine import default_engine

    out: dict = {}
    for m in metrics:
        try:
            rows = default_engine.run(config, QuerySpec(measures=[m])).rows
            if rows and rows[0].get(m) is not None:
                out[m] = float(rows[0][m])
        except Exception:
            continue
    return out


# ── Schema projections (so every surface renders the same intelligence the same way) ──────

def _registry_of(bundle):
    """The FigureRegistry attached to a bundle (Phase 29A), or None."""
    return getattr(bundle, "figures", None) if bundle is not None else None


# Phase 29A.5 — material-growth thresholds (strategic metric).
_HIST_MATERIAL = 10.0      # YoY % that counts as material growth
_FCAST_MATERIAL = 5.0      # forecast % that counts as material growth
_NEG_MATERIAL = 15.0       # a strategic negative this large makes the story a turnaround


def _growth_magnitude_archetype(current, registry, ranking, polarity, findings) -> str:
    """Promote a neutral/steady_state reading to growth_story (or turnaround) when the STRATEGIC
    metric grows materially YoY AND its forecast grows materially AND negatives do not dominate.

    Never overrides a decided story (growth_story/risk_alert/turnaround/opportunity) and never
    promotes when the polarity guard says negatives dominate — the protection is preserved.
    """
    if current not in (None, "", "steady_state"):
        return current
    # Polarity guard: a negative-dominant verdict is never promoted to growth.
    pol = getattr(getattr(polarity, "polarity", None), "value", None)
    if pol == "negative":
        return current

    lead = _strategic_lead(registry, ranking)
    fig = registry.get(lead) if (registry is not None and lead) else None
    if fig is None:
        return current
    hist, fc = fig.delta_pct, fig.forecast_growth
    if hist is None or fc is None:
        return current

    if hist >= _HIST_MATERIAL and fc >= _FCAST_MATERIAL:
        # Strong positives co-existing with strong strategic negatives → turnaround, not growth.
        if _has_strategic_negative(findings, ranking):
            return "turnaround"
        return "growth_story"
    return current


def _strategic_lead(registry, ranking) -> str | None:
    """The strategic metric that may drive the archetype — never a low-importance one."""
    if registry is not None and registry.lead_forecast_metric:
        return registry.lead_forecast_metric
    if ranking is not None:
        strat = sorted((p for p in ranking.profiles if p.tier == 1),
                       key=lambda p: (-p.importance_score, p.name))
        if strat:
            return strat[0].name
    return None


def _has_strategic_negative(findings, ranking) -> bool:
    """A material negative move on a strategic (tier ≤ 2) metric."""
    for f in findings or []:
        col = getattr(f, "column", None)
        sev = getattr(f, "severity", "")
        mag = abs(getattr(f, "magnitude_pct", 0) or 0)
        if sev in ("negative", "warning") and mag >= _NEG_MATERIAL:
            tier = 9
            if ranking is not None and col:
                prof = ranking.profile(col)
                tier = getattr(prof, "tier", 9) if prof else 9
            if tier <= 2:
                return True
    return False


def dashboard_intelligence_block(plan, bundle, intent=None) -> dict:
    """Project the shared intelligence into the dashboard schema fields the frontend renders:
    executive insights, evidence-backed recommendations, the forecast narrative, the objective,
    and any explicitly-requested-but-unavailable themes (S3/S6/S8/S9)."""
    block: dict = {}

    if bundle is not None:
        block["archetype"] = getattr(bundle, "archetype_id", None)
        insights = getattr(bundle, "insights", None) or []
        block["executiveInsights"] = [_dump(i) for i in insights[:10]]
        fn = _headline_forecast_narrative(bundle)
        if fn is not None:
            block["forecastNarrative"] = fn
        # Phase 29A.2: the dashboard's rendered board figures (the strategic KPIs it shows +
        # the lead forecast) — emitted from the registry so the gate can verify them.
        registry = _registry_of(bundle)
        if registry is not None:
            metrics = [getattr(i, "metric", "") for i in insights[:5] if getattr(i, "metric", "")]
            block["renderedFigures"] = [e.model_dump() for e in manifest_for(registry, metrics)]

    if plan is not None:
        recs = getattr(plan, "recommendations", None) or []
        block["recommendations"] = [_dump(r) for r in recs[:6]]
        obj = getattr(plan, "objective", None)
        brief = getattr(plan, "briefing", None)
        block["analysis"] = {
            "objective": getattr(obj, "statement", "") if obj else "",
            "mode": getattr(obj, "mode", "") if obj else "",
            "briefing": _dump(brief) if brief is not None else None,
            "autonomous": getattr(plan, "autonomous", False),
        }
        block["unavailable"] = _unavailable_themes(plan, intent)

    return block


def _headline_forecast_narrative(bundle) -> dict | None:
    """Surface the lead metric's ForecastNarrative (base/best/worst/confidence) (S6)."""
    fns = getattr(bundle, "forecast_narratives", None) or {}
    if not fns:
        return None
    insights = getattr(bundle, "insights", None) or []
    lead = insights[0].metric if insights and hasattr(insights[0], "metric") else None
    key = lead if lead in fns else next(iter(fns))
    n = fns[key]
    return {
        "metric": key,
        "headline": getattr(n, "headline", ""),
        "baseCase": getattr(n, "base_case", ""),
        "bestCase": getattr(n, "best_case", ""),
        "worstCase": getattr(n, "worst_case", ""),
        "confidence": getattr(n, "confidence_statement", ""),
    }


def _unavailable_themes(plan, intent) -> list[dict]:
    """Themes the prompt explicitly requested that the model cannot answer — stated, never
    silently substituted (S9)."""
    if intent is None or not getattr(intent, "prompt_driven", False):
        return []
    requested = {getattr(t, "value", t) for t in getattr(intent, "themes", [])}
    answerable = {q.theme for q in getattr(plan, "business_questions", []) if q.answerable}
    out: list[dict] = []
    for t in sorted(requested - answerable):
        out.append({
            "theme": t,
            "message": f"{t.replace('_', ' ').title()} analysis unavailable — "
                       f"the connected data has no supporting fields for it.",
        })
    return out


def _dump(obj) -> Any:
    """model_dump a pydantic object, pass through dicts."""
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    return obj
