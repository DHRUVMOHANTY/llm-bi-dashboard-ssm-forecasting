"""
Query-driven dashboard generation (Phase 20.5, slice 2; spec req #3).

Builds the *existing* DashboardSchema — same widget/layout/computedData contract the
frontend already renders — but every number comes from the semantic runtime
(SemanticModel + QuerySpecs through the cache-backed engine), NOT a raw CSV frame.
KPIs, charts, and the table are real grouped/aggregated semantic queries with correct
metric semantics (ratios recomposed); insights come from the unified findings engine.

Reuses the original builder's `_LayoutBuilder`, theme heuristic, and CognitionProfile
so a connector-backed dashboard is visually indistinguishable from a CSV one — there is
one dashboard schema, now sourceable from a warehouse.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from data_connectors.models import ConnectionConfig
from metric_engine.models import Additivity
from query_planner import OrderBy, QuerySpec, SortDir
from query_planner.models import Filter, FilterOp
from runtime_query_engine import default_engine
from schema_assembler.cognition import CognitionProfile, get_profile
from schema_assembler.dashboard_builder import _LayoutBuilder, _theme
from schema_assembler.models import (
    ChartComputedData,
    KpiComputedData,
    TableComputedData,
)
from metric_intelligence import build_metric_ranking
from semantic_cognition_adapter import derive_findings
from semantic_cognition_adapter.selectors import (
    coherent_focus,
    focus_dimensions as auto_dimensions,
    focus_measures as auto_measures,
    primary_time_dimension,
)
from semantic_validation import validate_widget
from semantic_validation.validator import dimension_quality_of
from drill_intelligence import detect_drill_paths as _detect_drill_paths
from dashboard_intelligence import parse_dashboard_intent, plan_filters, plan_kpis, plan_sections


# Sprint 2, Work Item 4 — additive schema versioning. The Evaluator Validation Sprint found
# EVERY persisted dashboard (81/81) had no version marker of any kind, making it impossible to
# tell which pipeline generation produced a given file without reverse-engineering file mtime —
# the root enabler of the stale-vs-fresh ambiguity both that sprint and Executive Quality Sprint 1
# had to work around. Purely additive: an older dashboard missing these keys still loads (the
# registry keys only on ``dashboardId``, per api/dashboard.py, and every consumer reads via
# ``dict.get(...)``), and no existing field is renamed or removed.
_DASHBOARD_SCHEMA_VERSION = "2.0"          # structural shape of this schema
_DASHBOARD_GENERATION_VERSION = "sprint2"  # which pipeline revision produced this dashboard
_ENGINE_VERSION = "1.0.0"                  # matches main.py's app/health version


def _lead_with(focus: list[str] | None, auto: list[str], cap: int) -> list[str]:
    """Prompt-focused names lead, then auto-selected ones fill the remaining slots."""
    ordered: list[str] = []
    for name in [*(focus or []), *auto]:
        if name not in ordered:
            ordered.append(name)
    return ordered[:cap]


def _is_structural_or_technical(name: str) -> bool:
    """v1.2 Task 6 — Record Count/Row Count/primary keys/IDs/data-quality metrics must never
    surface as an executive KPI or forecast. Name-pattern check only (Phase 67A Ruleset 1),
    independently duplicated per this project's own established convention (Phase 66B)."""
    try:
        from executive_metric_intelligence import MetricClass, classify_metric
    except Exception:                                                    # pragma: no cover
        return False
    return classify_metric(name).metric_class in (MetricClass.STRUCTURAL, MetricClass.TECHNICAL)


def build_query_dashboard(
    config: ConnectionConfig,
    theme: str | None = None,
    verbosity: str = "medium",
    time_grain: str = "month",
    focus_measures: list[str] | None = None,
    focus_dimensions: list[str] | None = None,
    prompt: str | None = None,
    filters: list[Filter] | None = None,
    include_filters: bool = True,
    forecasts: dict[str, Any] | None = None,
    fb: Any | None = None,
    ranking: Any | None = None,
    bundle: Any | None = None,
    plan: Any | None = None,
    adapter: Any | None = None,
    metric: str | None = None,
) -> dict[str, Any]:
    """Assemble a DashboardSchema dict for a connected source via the semantic runtime.

    When ``focus_measures`` / ``focus_dimensions`` are supplied (Communication Studio
    intent), they lead the KPI set and chart breakdowns; auto-selection fills the rest.

    ``prompt`` (free text) is read into a `DashboardIntent` — the ordered analytical
    themes the viewer asked for (Phase 22.5). The intent is surfaced on the schema so the
    dashboard can prove prompt understanding; the section planner (slice 2) consumes it.

    ``adapter`` — an optional Phase 54B Narrative Adapter (feature-flagged; default ``None``).
    Its authored business context is attached to the schema as read-only traceability, and (v2.0
    Task 1/2) is now also passed to ``build_context``'s headline gate so the dashboard-section
    headline benefits from authored KPI importance when available — it never changes chart,
    layout, filter or formatting choices, only which metric the Executive Metric Hierarchy
    considers the correct headline. When omitted or disabled, headline selection falls back to
    the classifier's own metric-intelligence-tier rules (unchanged from pre-v2.0 for that case).

    ``metric`` — RFC-001 (Rendering Coherence Audit, Repair Priority Item 1): the canonical,
    already-selected executive headline (``ca.metric``), passed through to
    ``decision_layer.decision_layer_block`` so the dashboard's decisionLayer forecast outlook
    describes the same metric the headline text does. Default ``None`` — byte-identical to
    pre-RFC-001 behavior; only ``studio_session/orchestrator.py``'s live call site supplies it.
    """
    profile = get_profile(verbosity)
    model_bundle = default_engine.get_bundle(config)
    model, catalog = model_bundle.model, model_bundle.catalog

    # Phase 28: when the Intelligence Layer already computed findings + ranking for this
    # request, REUSE them — the dashboard must not re-derive its own (one analysis per request).
    # Otherwise (direct/legacy callers) fall back to the Phase 24 parallel computation.
    intent = parse_dashboard_intent(prompt)
    if fb is None or ranking is None:
        with ThreadPoolExecutor(max_workers=2) as _pool:
            _fb_f = _pool.submit(derive_findings, config, time_grain=time_grain) if fb is None else None
            _ranking_f = _pool.submit(build_metric_ranking, model, catalog) if ranking is None else None
            if _fb_f is not None:
                fb = _fb_f.result()
            if _ranking_f is not None:
                ranking = _ranking_f.result()

    # Keep prompt focus grain-coherent (single fact, joinable non-descriptive dims) so a
    # greedy text match can't mix facts or pick empty dimensions; auto-selection fills gaps.
    focus_measures, focus_dimensions = coherent_focus(model, focus_measures, focus_dimensions)
    measures = _lead_with(focus_measures, auto_measures(model, catalog, max(profile.kpi_count, 3)),
                          max(profile.kpi_count, 3))
    dimensions = _lead_with(focus_dimensions, auto_dimensions(model, 3), 3)
    time_dim = primary_time_dimension(model)

    # Prompt-aware section plan (Phase 22.5 slice 2): section structure decided from ranking
    # + intent before any widget is built.
    section_plan = plan_sections(intent, model, catalog, ranking, fb.findings)

    # Executive KPI row: strategic-first via Metric Intelligence (Revenue/Profit/Margin lead;
    # operational per-unit/volume can never outrank them). Studio focus measures still lead.
    kpi_measures = _lead_with(focus_measures, plan_kpis(model, catalog, ranking, intent,
                                                        profile.kpi_count), profile.kpi_count)

    # finding-derived trend % per measure (reuse cognition, don't recompute)
    trend_pct = {f.column: f.magnitude_pct for f in fb.findings if f.kind == "kpi_move"}

    layout = _LayoutBuilder()
    widgets: list[dict[str, Any]] = []
    from time_intelligence import best_time_signal
    from dashboard_intelligence import DashboardTheme, build_context, plan_section_widgets

    ctx = build_context(model, catalog, ranking, time_dim, preferred_dims=focus_dimensions, adapter=adapter)
    validation = {"accepted": [], "repaired": [], "rejected": []}
    seen_charts: set = set()
    seen_kpis: set = set()   # dedup KPIs by computed value+sparkline (kills "Growth KPI"==Revenue)
    base_kpi_values: dict = {}   # metric → current value, to suppress flat projections
    section_explain: list[dict[str, Any]] = []
    forecasts = forecasts or {}
    forecast_explain: list[dict[str, Any]] = []

    # ── Executive Summary (briefing layer above the dashboard — Phase 22.5 slice 6) ──
    from dashboard_intelligence import build_executive_briefing
    headline = ctx.headline
    headline_value, headline_format = None, "number"
    if headline:
        hmdef = catalog.get(headline)
        headline_format = hmdef.format_hint if hmdef else "number"
        hrows = _run(config, QuerySpec(measures=[headline], filters=filters or []))
        if hrows and hrows[0].get(headline) is not None:
            headline_value = float(hrows[0][headline])
            # Analytics Quality Sprint 1 — semantic-type-aware scaling replaces the old
            # "if headline_format == 'percent': *= 100.0", which scaled the WRONG case (see
            # semantic_registry/rendering.py's module docstring for the exact bug).
            from semantic_registry import classify_semantic_type, render_display_value, render_rule_for
            _h_profile = ranking.profile(headline) if ranking is not None else None
            _h_class = classify_semantic_type(headline, profile=_h_profile,
                                              format_hint=headline_format, adapter=adapter)
            _h_rule = render_rule_for(_h_class.semantic_type)
            headline_value = render_display_value(headline_value, _h_rule)
            headline_format = _h_rule.legacy_format
    hsig = best_time_signal(config, headline) if (headline and time_dim) else None
    briefing = build_executive_briefing(
        headline=headline, headline_value=headline_value, headline_format=headline_format,
        grain=time_grain, fb=fb, time_signal=hsig, forecasts=forecasts, limit=5)

    sections: list[dict[str, Any]] = []

    # ── KPI overview FIRST (DS v2 hierarchy: the metric anchor leads; numbers before narrative,
    #    the Stripe/Linear pattern). Strategic-first via Metric Intelligence; semantic deltas. ──
    sections.append(
        {"id": "kpi_overview", "title": "Key Metrics", "description": "Top-line performance · ranked by strategic importance"})
    layout.section_header("kpi_overview")

    # Phase 24 S4: each KPI runs 3 independent queries (total, sparkline, time signal) —
    # build all KPI widgets concurrently to eliminate the N×3 sequential query chain.
    _enrichment = getattr(model, "enrichment", None)

    def _build_kpi(mname: str) -> tuple[str, dict]:
        wid = f"kpi_{_slug(mname)}"
        signal = best_time_signal(config, mname) if time_dim else None
        w = _kpi_widget(config, wid, mname, catalog, time_dim, time_grain,
                        trend_pct.get(mname), signal, filters, enrichment=_enrichment,
                        ranking=ranking, adapter=adapter)
        w["section"] = "kpi_overview"
        return wid, w

    kpi_ids: list[str] = []
    if kpi_measures:
        with ThreadPoolExecutor(max_workers=min(len(kpi_measures), 6)) as _pool:
            for wid, w in _pool.map(_build_kpi, kpi_measures):
                kpi_ids.append(wid)
                widgets.append(w)
                # Register the headline KPIs so a later "Growth KPI"/"Customer Growth" that
                # resolves to the same measure+value+sparkline is dropped as a duplicate.
                cd = w.get("computedData") or {}
                if cd.get("value") is not None:
                    seen_kpis.add((w.get("metric"), cd.get("value"),
                                   tuple((cd.get("sparkline") or [])[:6])))
                    base_kpi_values[w.get("metric")] = cd.get("value")
    if profile.kpi_spotlight:
        layout.kpi_spotlight(kpi_ids)
    else:
        layout.kpi_row(kpi_ids)

    # ── Executive Summary (briefing layer BELOW the metric anchor — Phase 22.5 slice 6) ──
    _es_sev = {"positive": "positive", "negative": "warning",
               "mixed": "info", "neutral": "info"}.get(briefing.polarity or "neutral", "info")
    widgets.append({"id": "exec_summary", "type": "insight", "section": "executive_summary",
                    "title": "Executive Summary", "text": briefing.summary,
                    "severity": _es_sev, "tags": []})
    diverse_ids: list[str] = []
    for i, cf in enumerate(briefing.selected):
        wid = f"exec_insight_{i}"
        widgets.append({"id": wid, "type": "insight", "section": "executive_summary",
                        "title": cf.title or cf.category.title(), "text": cf.detail,
                        "severity": cf.severity or "info",
                        "tags": [t for t in (cf.column, cf.dimension) if t]})
        diverse_ids.append(wid)
    sections.append({"id": "executive_summary", "title": "Executive Summary",
                     "description": "Key signals and risk factors for executive review"})
    layout.section_header("executive_summary")
    layout.full_width("exec_summary", h=2)
    for start in range(0, len(diverse_ids), 3):
        layout.insights_row(diverse_ids[start:start + 3])

    # ── Theme sections (Phase 22.5 slice 4): only supported sections, each populated
    #    by the intent-aware widget map; never a fake or empty section. ─────────────
    theme_by_value = {t.value: t for t in DashboardTheme}
    for sec in section_plan.supported():
        if sec.id == "kpi_overview":
            continue
        theme = theme_by_value.get(sec.theme)
        if theme is None:
            continue
        if sec.id == "forecast_outlook":
            # First-class forecast section from server-side Mamba ForecastConfidence
            # (Phase 22.5 slice 5) — quality-gated; never the generic chart path.
            rendered = _render_forecast_section(
                sec, forecasts, ctx, catalog, time_grain, widgets, layout, forecast_explain,
                base_values=base_kpi_values)
            if rendered["selected_widgets"]:
                sections.append({"id": sec.id, "title": sec.title, "description": sec.description})
            section_explain.append(rendered)
            continue
        if sec.id == "risks_opportunities":
            # Folded into the diversified Executive Summary briefing (slice 6) — risk and
            # opportunity findings surface there, so we don't render a duplicate section.
            continue
        wplan = plan_section_widgets(theme, sec.id, sec.score, model, catalog, ranking,
                                     intent, ctx, fb.findings, model_bundle.graph)
        rendered = _render_section(
            sec, wplan, config, model, catalog, ranking, model_bundle.graph, time_grain, time_dim,
            filters, best_time_signal, widgets, layout, seen_charts, validation, forecasts,
            seen_kpis=seen_kpis)
        if rendered["selected_widgets"]:
            sections.append({"id": sec.id, "title": sec.title, "description": sec.description})
        section_explain.append(rendered)

    # ── Executive filter bar (Phase 22.5 slice 3) ─────────────────────────────────
    # A curated, ranked filter set: a focused primary row rendered by default + a
    # secondary set kept one click away. Skipped on recompute (options don't change).
    filter_specs: list[dict[str, Any]] = []
    filter_set: dict[str, Any] = {"primary": [], "secondary": []}
    fset = None
    if include_filters:
        order_measure = kpi_measures[0] if kpi_measures else (measures[0] if measures else None)
        fset = plan_filters(
            model, catalog, ranking, intent, graph=model_bundle.graph,
            distinct_values=lambda d: _distinct_values(config, d, order_measure),
        )
        filter_specs = [_filter_spec(f) for f in fset.primary_filters]
        filter_set = {
            "primary": [_filter_spec(f) for f in fset.primary_filters],
            "secondary": [_filter_spec(f) for f in fset.secondary_filters],
        }

    # ── Dashboard quality score + bounded auto-repair (Phase 22.5 slice 8) ─────────
    quality = _score_and_repair(
        intent=intent, section_plan=section_plan, ranking=ranking, kpi_measures=kpi_measures,
        ctx=ctx, briefing=briefing, fset=fset, sections=sections, widgets=widgets, layout=layout,
        config=config, model=model, catalog=catalog, graph=model_bundle.graph, time_grain=time_grain,
        filters=filters, validation=validation)

    # Sprint 2, Work Item 3 — a bare ``_slug(model.name)[:12]`` truncation collided across every
    # dataset sharing a path prefix (e.g. every ``/app/data/hpcl_*`` CSV truncates to the same
    # 12 chars, "app_data_hpc"), so generating one HPCL domain's dashboard silently overwrote
    # another's file on disk (confirmed live: pipeline/lpg/supply_chain/manufacturing all collided).
    # ``safe_dataset_slug`` already solves exactly this for memo/presentation ids (Phase 30.5/30.6:
    # readable basename + a short hash of the FULL identity) — reused here rather than inventing a
    # second scheme. Additive: only changes ids assigned to NEWLY generated dashboards; existing
    # persisted files keep whatever id they already have and load unchanged (Work Item 4).
    from schema_assembler.presentation_builder import safe_dataset_slug
    schema = {
        "dashboardId": f"sem-{safe_dataset_slug(model.name)}-{profile.level}",
        "schemaVersion": _DASHBOARD_SCHEMA_VERSION,
        "generationVersion": _DASHBOARD_GENERATION_VERSION,
        "generatedTimestamp": datetime.now(timezone.utc).isoformat(),
        "engineVersion": _ENGINE_VERSION,
        "title": f"{model.name} — Executive Dashboard",
        "description": f"Strategic performance analytics across {len(model.entities)} "
                       f"business domain{'s' if len(model.entities) != 1 else ''}.",
        "industry": "Business",
        "datasetId": fb.source_name,
        "source": {"semantic": True, "entities": [e.name for e in model.entities]},
        "theme": {"themeId": _theme(None, theme)},
        "verbosity": profile.level,
        "density": profile.density,
        "gridRowHeight": profile.grid_row_height,
        "gridMargin": profile.grid_margin,
        "filters": filter_specs,
        "filterSet": filter_set,
        "sections": sections,
        "widgets": widgets,
        "layouts": layout.entries,
        "archetype": fb.archetype,
        "intent": {
            "themes": [t.value for t in intent.themes],
            "focus": intent.focus,
            "promptDriven": intent.prompt_driven,
            "confidence": intent.confidence,
            "matched": intent.matched,
            "prompt": intent.raw_prompt,
        },
        "sectionPlan": {
            "sections": [
                {"id": s.id, "title": s.title, "description": s.description,
                 "theme": s.theme, "intentPriority": s.intent_priority,
                 "modelSupport": s.model_support, "score": s.score,
                 "supported": s.supported, "matchedToken": s.matched_token}
                for s in section_plan.sections
            ],
            "requestedThemes": section_plan.requested_themes,
            "coveredThemes": section_plan.covered_themes,
            "promptCoverage": section_plan.prompt_coverage,
        },
        "drillPaths": [
            {"name": p.name, "kind": p.kind.value, "levels": p.levels, "confidence": p.confidence}
            for p in _detect_drill_paths(model, model_bundle.graph)
        ],
        "validation": validation,
        "sectionWidgets": section_explain,
        "forecast": forecast_explain,
        "executiveSummary": {
            "summary": briefing.summary,
            "summaryReason": briefing.summary_reason,
            "selectedFindings": [cf.model_dump() for cf in briefing.selected],
            "excludedFindings": [cf.model_dump() for cf in briefing.excluded],
            "diversityScore": briefing.diversity_score,
            "polarity": briefing.polarity,
        },
        "quality": quality.model_dump(),
    }

    # Phase 28: surface the shared intelligence (one bundle + one plan) on the dashboard —
    # executive insights, evidence-backed recommendations, the forecast narrative, the
    # objective, and any requested-but-unavailable themes. No re-analysis: this is a
    # projection of the AnalysisPlan + AnalyticsBundle the Intelligence Layer already built.
    if bundle is not None or plan is not None:
        from intelligence_layer import dashboard_intelligence_block
        schema.update(dashboard_intelligence_block(plan, bundle, intent))

    # Phase 29B.4: decision-first consumption — render the finished intelligence
    # (briefing → drivers → risks → recommendations → forecast) at the TOP, demoting the KPI
    # grid to supporting evidence. Consumes only the existing bundle; creates nothing new.
    if bundle is not None:
        from decision_layer import decision_layer_block
        schema["decisionLayer"] = decision_layer_block(bundle, ranking=ranking, metric=metric)

    # 54F wiring: attach adapter-sourced business context (additive; None → byte-identical).
    # Computed after the whole schema is assembled, so it can never influence a KPI, chart, layout,
    # filter, formatting or the quality score. Read-only lineage/traceability only.
    business_ctx = _business_context_from_adapter(adapter)
    if business_ctx is not None:
        schema["businessContext"] = business_ctx

    # 55E wiring: attach scoped, metric-specific authored dashboard enrichment (additive; None →
    # byte-identical). Computed after the schema is fully assembled, so it can never influence any
    # KPI, chart, layout, filter, formatting or quality score. Lazy import for consistency with 55D.
    if adapter is not None:
        try:
            from narrative_enrichment import enrich_dashboard_schema as _enrich_dash  # noqa: PLC0415
            schema = _enrich_dash(schema, adapter, metric=ctx.headline)
        except Exception:
            pass

    return schema


# ── dashboard quality + auto-repair (Phase 22.5 slice 8) ───────────────────────────

def _score_and_repair(*, intent, section_plan, ranking, kpi_measures, ctx, briefing, fset,
                      sections, widgets, layout, config, model, catalog, graph, time_grain,
                      filters, validation):
    """Grade the assembled dashboard; if it falls short, attempt bounded auto-repair
    (add a supported-but-missing requested section — never fabricate one), then re-grade."""
    from dashboard_intelligence import (
        DashboardTheme, missing_supported_themes, score_dashboard)

    def _grade(repairs):
        rendered_ids = [s["id"] for s in sections]
        wps: dict[str, int] = {}
        for w in widgets:
            wps[w.get("section", "")] = wps.get(w.get("section", ""), 0) + 1
        fsec = section_plan.by_theme(DashboardTheme.FORECAST.value)
        return score_dashboard(
            intent=intent, section_plan=section_plan, ranking=ranking,
            kpi_measures=kpi_measures, headline=ctx.headline,
            diversity_score=briefing.diversity_score,
            primary_filters=(fset.primary_filters if fset else []),
            forecast_requested=DashboardTheme.FORECAST in intent.themes,
            forecast_supported=bool(fsec and fsec.supported),
            forecast_rendered="forecast_outlook" in rendered_ids,
            has_exec_summary="executive_summary" in rendered_ids,
            rendered_section_ids=rendered_ids, widgets_per_section=wps,
            briefing_categories={cf.category for cf in briefing.selected},
            repairs_applied=repairs)

    quality = _grade([])
    if quality.renderable:
        return quality

    # Bounded repair: add supported requested sections that didn't render (no faking).
    repairs: list[str] = []
    for theme_val in missing_supported_themes(intent, section_plan, [s["id"] for s in sections]):
        sec = section_plan.by_theme(theme_val)
        if sec and _repair_add_section(sec, ctx, config, model, catalog, ranking, graph,
                                       time_grain, filters, widgets, layout, sections, validation):
            repairs.append(f"added {sec.id}")
    return _grade(repairs) if repairs else quality


def _repair_add_section(sec, ctx, config, model, catalog, ranking, graph, time_grain,
                        filters, widgets, layout, sections, validation) -> bool:
    """Add a single validated fallback chart (headline by the theme's best breakdown dim)
    for a supported-but-empty section. Returns True if a real, validated widget was added."""
    from dashboard_intelligence.models import DashboardTheme
    from dashboard_intelligence.widget_planner import _theme_breakdown_dim

    if not ctx.headline:
        return False
    dim = _theme_breakdown_dim(DashboardTheme(sec.theme), model, ranking)
    if not dim:
        return False
    v = validate_widget(config=config, model=model, catalog=catalog, graph=graph, ranking=ranking,
                        metric=ctx.headline, dimension=dim, widget_type="chart",
                        is_time=False, time_grain=time_grain)
    if not v.valid:
        validation["rejected"].append(v.explain())
        return False
    validation["accepted"].append(v.explain())
    wid = f"{sec.id}_repair_chart"
    w = _chart_widget(config, wid, ctx.headline, dim, "bar", False, time_grain, filters,
                      direction="desc", limit=12, section=sec.id)
    w["section"] = sec.id
    w["title"] = f"{ctx.headline} by {dim}"
    widgets.append(w)
    sections.append({"id": sec.id, "title": sec.title, "description": sec.description})
    layout.section_header(sec.id)
    layout.chart_pair_equal(wid, None)
    return True


# ── section rendering (Phase 22.5 slice 4) ─────────────────────────────────────────

def _render_section(sec, wplan, config, model, catalog, ranking, graph, time_grain, time_dim,
                    filters, best_time_signal, widgets, layout, seen_charts, validation,
                    forecasts=None, seen_kpis=None) -> dict:
    """Materialise a SectionWidgetPlan into real widgets (charts validated, never empty)
    + layout, returning the explainability record (req #9)."""
    sid = sec.id
    kpi_ids: list[str] = []
    forecast_ids: list[str] = []
    chart_ids: list[str] = []
    insight_ids: list[str] = []
    selected: list[str] = []
    rejected: list[dict] = [{"label": r.label, "reason": r.reason} for r in wplan.rejected]
    i = 0

    for spec in wplan.specs:
        i += 1
        if spec.kind == "kpi":
            wid = f"{sid}_kpi_{i}"
            signal = best_time_signal(config, spec.measure) if (spec.growth and spec.measure) else None
            w = _kpi_widget(config, wid, spec.measure, catalog, time_dim, time_grain,
                            None, signal, filters)
            # Deduplicate ONLY the growth-relabel KPIs ("Growth KPI"/"Customer Growth"): these
            # carry growth=True yet resolve to the SAME number+sparkline as the headline measure
            # they shadow, so they render the same value twice under a different name. A regular
            # section KPI (e.g. Profit in the profitability section) is NOT a relabel and is kept
            # even if it also appears in the overview.
            cd = w.get("computedData") or {}
            kkey = (spec.measure, cd.get("value"), tuple((cd.get("sparkline") or [])[:6]))
            if (spec.growth and seen_kpis is not None and cd.get("value") is not None
                    and kkey in seen_kpis):
                rejected.append({"label": spec.label, "reason": "duplicate growth KPI (= headline measure)"})
                continue
            w["section"] = sid
            w["title"] = spec.label
            widgets.append(w); kpi_ids.append(wid); selected.append(spec.label)

        elif spec.kind == "chart":
            key = (spec.measure, spec.dimension, spec.is_time, spec.direction)
            if key in seen_charts:
                rejected.append({"label": spec.label, "reason": "duplicate breakdown"}); continue
            v = validate_widget(config=config, model=model, catalog=catalog, graph=graph,
                                ranking=ranking, metric=spec.measure, dimension=spec.dimension,
                                widget_type="chart", is_time=spec.is_time, time_grain=time_grain)
            if not v.valid:
                validation["rejected"].append(v.explain())
                rejected.append({"label": spec.label, "reason": "failed semantic validation"}); continue
            validation["accepted"].append(v.explain())
            seen_charts.add(key)
            wid = f"{sid}_chart_{i}"
            w = _chart_widget(config, wid, spec.measure, spec.dimension, spec.chart_type,
                              spec.is_time, time_grain, filters,
                              direction=spec.direction, limit=spec.limit or 12,
                              title=spec.label, section=sid)
            w["section"] = sid; w["title"] = spec.label or f"{spec.measure} by {spec.dimension}"
            widgets.append(w); chart_ids.append(wid); selected.append(spec.label)

        elif spec.kind == "forecast":
            wid = f"{sid}_forecast_{i}"
            w, n = _forecast_widget(config, wid, spec.measure, spec.dimension, time_grain,
                                    server_forecast=(forecasts or {}).get(spec.measure))
            if n < 4:
                rejected.append({"label": spec.label, "reason": "series too short to forecast"}); continue
            w["section"] = sid; w["title"] = f"{spec.label} · {spec.measure}"
            widgets.append(w); forecast_ids.append(wid); selected.append(spec.label)

        elif spec.kind == "insight":
            wid = f"{sid}_insight_{i}"
            widgets.append({"id": wid, "type": "insight", "section": sid,
                            "title": spec.title or spec.label, "text": spec.text or "",
                            "severity": spec.severity, "tags": spec.tags})
            insight_ids.append(wid); selected.append(spec.label)

        elif spec.kind == "concentration":
            w = _concentration_insight(config, f"{sid}_conc_{i}", sid, spec, catalog, filters)
            if w is None:
                rejected.append({"label": spec.label, "reason": "no data for concentration"}); continue
            widgets.append(w); insight_ids.append(w["id"]); selected.append(spec.label)

        elif spec.kind == "projection":
            w = _projection_insight(config, f"{sid}_proj_{i}", sid, spec, best_time_signal)
            if w is None:
                rejected.append({"label": spec.label, "reason": "no trend signal to project"}); continue
            widgets.append(w); insight_ids.append(w["id"]); selected.append(spec.label)

    # layout
    if kpi_ids or forecast_ids or chart_ids or insight_ids:
        layout.section_header(sid)
    if kpi_ids:
        layout.kpi_row(kpi_ids)
    for fid in forecast_ids:
        layout.forecast_row(fid, None)
    j = 0
    while j < len(chart_ids):
        layout.chart_pair_equal(chart_ids[j], chart_ids[j + 1] if j + 1 < len(chart_ids) else None)
        j += 2
    for start in range(0, len(insight_ids), 3):
        layout.insights_row(insight_ids[start:start + 3])

    return {"section": sid, "support_score": round(sec.score, 3),
            "selected_widgets": selected, "rejected_widgets": rejected,
            "reason": wplan.reason}


def _forecast_grain_phrase(grain: str) -> str:
    """Phase 34 (D5): per-period label so a projected KPI is never misread as a total.

    The Mamba projection is one period's value (fc[-1], e.g. ~$34/month). Next to a
    $2.3K annual total it looks like a -98% collapse only because it is UNLABELED.
    Annual grain IS the total, so it needs no suffix."""
    g = (grain or "month").lower()
    return {
        "day": "per day", "daily": "per day",
        "week": "per week", "weekly": "per week",
        "month": "per month", "monthly": "per month",
        "quarter": "per quarter", "quarterly": "per quarter",
    }.get(g, "")


def _render_forecast_section(sec, forecasts, ctx, catalog, grain, widgets, layout,
                             forecast_explain, base_values=None) -> dict:
    """First-class Forecast & Outlook section from server-side Mamba ForecastConfidence
    (Phase 22.5 slice 5): a forecast chart (+ confidence band), projected KPIs
    (Revenue/Orders/Customers), and a quality-honest narrative — all from one source.
    Quality-gated: a forecast below threshold is recorded as rejected, never shown."""
    sid = sec.id
    selected: list[str] = []
    rejected: list[dict] = []
    kpi_ids: list[str] = []
    forecast_ids: list[str] = []
    insight_ids: list[str] = []
    headline_done = False

    # Headline first, then every measure the caller actually forecast (incl. all counts).
    ordered: list[str] = []
    for m in [ctx.headline, *forecasts.keys()]:
        if m and m in forecasts and m not in ordered:
            ordered.append(m)

    for m in ordered:
        fc = forecasts.get(m)
        if fc is None:
            continue
        # v1.2 Task 6 — Record Count/Row Count/primary keys/IDs must never surface as an
        # executive forecast, whether as the headline chart or a "Projected {m}" KPI tile.
        if _is_structural_or_technical(m):
            rejected.append({"label": f"Projected {m}",
                              "reason": "structural/technical metric suppressed from executive surface"})
            continue
        forecast_explain.append({
            "selected_metric": m, "forecast_quality": fc.forecast_quality,
            "confidence": fc.confidence, "horizon": fc.horizon,
            "quality_label": fc.quality_label, "renderable": fc.renderable, "reason": fc.reason})
        if not fc.renderable:
            rejected.append({"label": f"Projected {m}", "reason": fc.reason})
            continue
        if not headline_done:
            cwid = f"{sid}_forecast_chart"
            # Phase 30: standardized forecast metadata + artifact link. Ships the SERVER forecast
            # arrays (the frontend never re-runs Mamba), model="Mamba SSM", horizon in days.
            from analytic_artifact import artifact_id_for, forecast_metadata
            meta = forecast_metadata(fc)
            widgets.append({
                "id": cwid, "type": "forecast", "section": sid,
                "title": f"Forecast · {m}", "metric": m, "model": meta.model,
                "forecastDays": meta.horizon_days, "confidenceInterval": True,
                "artifactId": artifact_id_for(m), "forecastMeta": meta.model_dump(),
                # v1.2 Task 3 — every forecast answers "why" (pattern/trend/CI/missing evidence)
                # and is labeled Strategic or Exploratory rather than presented as settled fact.
                "forecastType": fc.forecast_type, "why": fc.why(),
                "computedData": {"historical": fc.historical, "forecast": fc.forecast,
                                 "lower": fc.lower, "upper": fc.upper, "labels": fc.labels}})
            forecast_ids.append(cwid); selected.append("Forecast Chart")
            iwid = f"{sid}_forecast_narr"
            widgets.append({
                "id": iwid, "type": "insight", "section": sid, "title": "Forecast Outlook",
                "text": fc.narrative(),
                "severity": "positive" if (fc.projected_growth_pct or 0) >= 0 else "warning",
                "tags": [m, f"{fc.quality_label} confidence"]})
            insight_ids.append(iwid); selected.append("Forecast Narrative")
            headline_done = True
        # Skip a FLAT projection: a static measure (e.g. Product Count = 77 → projected 77)
        # adds no information and renders as a duplicate of its current KPI.
        base = (base_values or {}).get(m)
        if base is not None and abs(round(float(fc.projected_value), 2) - round(float(base), 2)) < 0.01:
            rejected.append({"label": f"Projected {m}", "reason": "flat projection (= current value)"})
            continue
        # Projected KPI for every measure that cleared the threshold.
        kwid = f"{sid}_proj_{_slug(m)}"
        mdef = catalog.get(m)
        # Phase 34 (D5): the projected value is per-period — label the grain in the title so
        # "$34.48" is never compared against an annual total as if it were one.
        gphrase = _forecast_grain_phrase(fc.grain)
        title = f"Projected {m}" + (f" ({gphrase})" if gphrase else "")
        widgets.append({
            "id": kwid, "type": "kpi", "section": sid, "title": title, "metric": m,
            "format": mdef.format_hint if mdef else "number",
            "grainLabel": gphrase or None,
            "forecastType": fc.forecast_type,
            "comparison": {"type": "percentage_change",
                           "label": f"projected {gphrase} · next {fc.horizon} {fc.grain}s"
                                    if gphrase else f"projected · next {fc.horizon} {fc.grain}s",
                           "changePercent": fc.projected_growth_pct},
            "computedData": {"value": fc.projected_value, "changePercent": fc.projected_growth_pct,
                             "sparkline": (fc.historical + fc.forecast)[-12:] or None}})
        kpi_ids.append(kwid); selected.append(f"Projected {m}")

    if selected:
        layout.section_header(sid)
        for fid in forecast_ids:
            layout.forecast_row(fid, None)
        if kpi_ids:
            layout.kpi_row(kpi_ids)
        if insight_ids:
            layout.insights_row(insight_ids)

    reason = ("forecast rendered from Mamba projection" if selected
              else "no forecast cleared the quality threshold")
    return {"section": sid, "support_score": round(sec.score, 3),
            "selected_widgets": selected, "rejected_widgets": rejected, "reason": reason}


def _concentration_insight(config, wid, sid, spec, catalog, filters) -> dict | None:
    # Never group an executive concentration finding by an identifier / free-text field
    # ("top 5 Customer First Name account for 98%" is meaningless).
    from semantic_cognition_adapter.selectors import is_identifier_dim
    if is_identifier_dim(spec.dimension):
        return None
    rows = _run(config, QuerySpec(measures=[spec.measure], dimensions=[spec.dimension],
                                  filters=filters or [],
                                  order_by=[OrderBy(field=spec.measure, direction=SortDir.DESC)]))
    vals = [float(r[spec.measure]) for r in rows if r.get(spec.measure) is not None]
    total = sum(vals)
    if not vals or total <= 0:
        return None
    n = min(spec.limit or 5, len(vals))
    share = 100.0 * sum(vals[:n]) / total
    sev = "warning" if share >= 60 else "info"
    text = (f"The top {n} {spec.dimension} account for {share:.0f}% of {spec.measure} "
            f"across {len(vals)} {spec.dimension} values — "
            f"{'high concentration worth monitoring' if share >= 60 else 'a healthy spread'}.")
    return {"id": wid, "type": "insight", "section": sid, "title": "Concentration",
            "text": text, "severity": sev, "tags": [spec.measure, spec.dimension]}


def _projection_insight(config, wid, sid, spec, best_time_signal) -> dict | None:
    sig = best_time_signal(config, spec.measure)
    if sig is None or sig.delta_pct is None:
        return None
    text = (f"{spec.measure} is trending {sig.delta_pct:+.1f}% {sig.period_label}; the Mamba SSM "
            f"forecast projects this trajectory forward over the coming periods.")
    sev = "positive" if sig.delta_pct >= 0 else "warning"
    return {"id": wid, "type": "insight", "section": sid, "title": "Projected Growth",
            "text": text, "severity": sev, "tags": [spec.measure]}


# ── widget builders ──────────────────────────────────────────────────────────────

def _kpi_widget(config, wid, mname, catalog, time_dim, grain, change_pct, time_signal=None,
                filters=None, enrichment=None, ranking=None, adapter=None) -> dict[str, Any]:
    mdef = catalog.get(mname)
    additive = mdef is not None and mdef.additivity is Additivity.FULLY_ADDITIVE
    fmt = mdef.format_hint if mdef else "number"
    flt = filters or []

    total_rows = _run(config, QuerySpec(measures=[mname], filters=flt))
    value = float(total_rows[0].get(mname) or 0) if total_rows else 0.0

    sparkline: list[float] | None = None
    if time_dim:
        ts = _run(config, QuerySpec(measures=[mname], dimensions=[time_dim],
                                    time_grain=grain, filters=flt,
                                    order_by=[OrderBy(field=time_dim, direction=SortDir.ASC)]))
        sparkline = [float(r[mname]) for r in ts if r.get(mname) is not None] or None

    # Analytics Quality Sprint 1 — Semantic Metric Registry classifies this KPI's actual
    # meaning and scales/validates its value accordingly. Replaces the old ad-hoc
    # "if fmt == 'percent': value *= 100.0", which scaled the case that was ALREADY in
    # percentage-point form (semantic_parser.measure_detector only ever assigns "percent"
    # once a column's values exceed 1.0) — the exact cause of Attrition Rate = 1154%,
    # Retention Rate = 8869%, Absenteeism = 447%. A genuine 0-1 fraction ("ratio") still
    # gets scaled up; an already-scaled percentage no longer gets scaled twice.
    from semantic_registry import (
        classify_semantic_type, expected_range_for, render_display_value, render_rule_for, validate,
    )
    profile = ranking.profile(mname) if ranking is not None else None
    classification = classify_semantic_type(mname, profile=profile, format_hint=fmt, adapter=adapter)
    rule = render_rule_for(classification.semantic_type)
    value = render_display_value(value, rule)
    if sparkline:
        sparkline = [render_display_value(v, rule) for v in sparkline]
    fmt = rule.legacy_format

    # Semantic time delta (YoY/QoQ/…) supersedes the crude trend % when available.
    comparison_label = "vs previous period"
    if time_signal is not None and time_signal.delta_pct is not None:
        change_pct = time_signal.delta_pct
        comparison_label = time_signal.period_label

    computed = KpiComputedData(value=round(value, 2), changePercent=change_pct,
                               sparkline=sparkline)
    comparison: dict[str, Any] = {"type": "percentage_change", "previousPeriod": True,
                                  "label": comparison_label}
    if change_pct is not None:
        comparison["changePercent"] = round(change_pct, 2)
    # Phase 43: a confident domain relabels a generically-named total-revenue KPI to the domain's
    # precise term for the card title only (DVD "Amount" → "Rental Revenue", Olist → "GMV"). The
    # metric key is untouched, so recompute/dedup/governance keep using the real measure name.
    title = mname
    try:
        from semantic_enrichment.kpi_library import domain_revenue_label
        title = domain_revenue_label(enrichment, mname, fmt) or mname
    except Exception:
        pass

    # Step 6 — Semantic Integrity: unit/type/range/formatting warning (never fatal) + the
    # itemized 0-100 score, both additive fields alongside the existing widget contract.
    vrange = expected_range_for(mname, classification.semantic_type, adapter=adapter, legacy_format=fmt)
    warning = validate(mname, classification.semantic_type, fmt, value, vrange)

    return {
        "id": wid, "type": "kpi", "section": "executive_summary",
        "title": title, "metric": mname,
        "aggregation": "SUM" if additive else "AVG",
        "format": fmt, "comparison": comparison,
        "computedData": computed.to_dict(),
        "semanticType": classification.semantic_type.value,
        "unit": rule.unit_label,
        "validationState": "warning" if warning is not None else "validated",
        "semanticWarning": warning.message if warning is not None else None,
    }


def _chart_widget(config, wid, mname, dname, chart_type, is_time, grain, filters=None,
                  direction="desc", limit=12, title=None, section="analytics") -> dict[str, Any]:
    flt = filters or []
    if is_time:
        rows = _run(config, QuerySpec(measures=[mname], dimensions=[dname],
                                      time_grain=grain, filters=flt,
                                      order_by=[OrderBy(field=dname, direction=SortDir.ASC)]))
    else:
        sort = SortDir.ASC if direction == "asc" else SortDir.DESC
        rows = _run(config, QuerySpec(measures=[mname], dimensions=[dname], filters=flt,
                                      order_by=[OrderBy(field=mname, direction=sort)],
                                      limit=limit))
    categories = [str(r.get(dname)) for r in rows]
    data = [round(float(r[mname]), 2) if r.get(mname) is not None else None for r in rows]
    computed = ChartComputedData(categories=categories, series=[{"name": mname, "data": data}])

    _title = title or f"{mname} by {dname}"
    widget: dict[str, Any] = {
        "id": wid, "type": "chart", "section": section or "analytics",
        "title": _title, "chartType": chart_type,
        "aggregation": "SUM", "filters": [],
        "style": {"showLegend": True, "smoothLines": chart_type in ("line", "area")},
        "xAxis": dname, "yAxis": mname,
        "computedData": computed.to_dict(),
    }
    return widget


def _forecast_widget(config, wid, measure, time_dim, grain, horizon: int = 12,
                     server_forecast=None):
    """A forecast widget for `measure`.

    Phase 30: when the shared server forecast (the bundle's single ForecastResult) is available,
    the widget ships its canonical arrays + standardized metadata so the frontend renders the
    SAME curve as the presentation and memo — it never re-runs Mamba client-side. Only when no
    server forecast exists (legacy/interactive add) does it fall back to a history-only widget
    that the frontend forecasts live. Returns (widget, point_count) to guard short series."""
    from analytic_artifact import artifact_id_for, forecast_metadata

    # Preferred path: the one server forecast, already computed once by the orchestrator.
    if server_forecast is not None and getattr(server_forecast, "renderable", False):
        fc = server_forecast
        meta = forecast_metadata(fc)
        hist = list(getattr(fc, "historical", []) or [])
        widget = {
            "id": wid, "type": "forecast", "section": "analytics",
            "title": f"{measure} Forecast", "metric": measure,
            "model": meta.model, "forecastDays": meta.horizon_days, "confidenceInterval": True,
            "artifactId": artifact_id_for(measure), "forecastMeta": meta.model_dump(),
            "computedData": {
                "historical": hist, "forecast": list(getattr(fc, "forecast", []) or []),
                "lower": list(getattr(fc, "lower", []) or []),
                "upper": list(getattr(fc, "upper", []) or []),
                "labels": list(getattr(fc, "labels", []) or []),
            },
        }
        return widget, len(hist)

    # Fallback: no shared forecast — supply a grain-bucketed history the frontend forecasts live.
    rows = _run(config, QuerySpec(measures=[measure], dimensions=[time_dim],
                                  time_grain=grain,
                                  order_by=[OrderBy(field=time_dim, direction=SortDir.ASC)]))
    historical: list[float] = []
    labels: list[str] = []
    for r in rows:
        if r.get(measure) is not None:
            historical.append(round(float(r[measure]), 2))
            labels.append(str(r.get(time_dim)))
    widget = {
        "id": wid, "type": "forecast", "section": "analytics",
        "title": f"{measure} Forecast", "metric": measure,
        "model": "Mamba SSM", "forecastDays": horizon * 30, "confidenceInterval": True,
        "computedData": {
            "historical": historical, "forecast": [], "lower": [], "upper": [],
            "labels": labels,
        },
    }
    return widget, len(historical)


def _table_widget(config, dname, measures, filters=None) -> dict[str, Any]:
    rows = _run(config, QuerySpec(measures=measures, dimensions=[dname], filters=filters or [],
                                  order_by=[OrderBy(field=measures[0], direction=SortDir.DESC)],
                                  limit=20))
    computed = TableComputedData(rows=rows, total=len(rows))
    return {
        "id": "table_summary", "type": "table", "section": "analytics",
        "title": f"{dname} by Performance",
        "columns": [dname, *measures], "sortable": True,
        "pagination": True, "pageSize": 10,
        "computedData": computed.to_dict(),
    }


def _best_table_dimension(model, dimensions, time_dim):
    """Highest-quality non-time dimension for the summary table (avoid a date breakdown)."""
    candidates = [d for d in dimensions if d != time_dim] or dimensions
    return max(candidates, key=lambda d: dimension_quality_of(model, d, time_dim))


# ── chart planning ───────────────────────────────────────────────────────────────

def _plan_charts(measures, dimensions, time_dim, cap):
    """Deterministic chart set: primary trend (line), primary breakdown (bar), then
    secondary breakdowns — chosen to support the headline measures."""
    specs: list[tuple[str, str, str, bool]] = []  # (measure, dimension, chartType, is_time)
    if not measures:
        return specs
    m0 = measures[0]
    if time_dim:
        specs.append((m0, time_dim, "line", True))
    if dimensions:
        specs.append((m0, dimensions[0], "bar", False))
    if len(measures) > 1 and dimensions:
        specs.append((measures[1], dimensions[0], "bar", False))
    if len(dimensions) > 1:
        specs.append((m0, dimensions[1], "bar", False))
    return specs[:cap]


# ── business-context traceability (Phase 54F — adapter-only, read-only) ─────────────

def _business_context_from_adapter(adapter) -> dict | None:
    """Assemble additive, read-only business-context traceability using ONLY the Narrative
    Adapter's public interfaces (Phase 54B) — pack + domain confidence, resolved KPIs (KPI
    traceability), business rules, relationships, and the per-object lineage each carries.

    Returns ``None`` when the adapter is absent, disabled or unavailable (feature-flag OFF), so the
    dashboard schema is byte-identical to the pre-wiring path. Dashboard generation consumes the
    adapter's public interfaces only (duck-typed — no hard EKL import); it never touches the context
    object's internals, changes no KPI, chart, layout or formatting, applies no heuristic and calls
    no LLM. It only surfaces authored business context alongside the unchanged dashboard."""
    if adapter is None or not getattr(adapter, "is_available", False):
        return None
    domain = adapter.business_domain()
    expl = adapter.explainability()
    return {
        "source": "narrative_adapter",
        "domain": domain.to_dict() if domain else None,
        "resolvedKpis": [k.to_dict() for k in adapter.resolved_kpis()],
        "businessRules": [r.to_dict() for r in adapter.business_rules()],
        "relationships": [r.to_dict() for r in adapter.relationships()],
        "explainability": expl.to_dict() if expl else None,
        "confidence": adapter.confidence(),
    }


# ── helpers ──────────────────────────────────────────────────────────────────────

def _run(config, spec) -> list[dict]:
    try:
        return default_engine.run(config, spec).rows
    except Exception:
        return []


def _distinct_values(config, dim_name: str, order_measure: str | None, limit: int = 40) -> list[str]:
    """Top distinct values of a dimension for a filter dropdown — ordered by the headline
    measure (most material values first) so the choices an executive cares about lead."""
    order_by = ([OrderBy(field=order_measure, direction=SortDir.DESC)] if order_measure else
                [OrderBy(field=dim_name, direction=SortDir.ASC)])
    measures = [order_measure] if order_measure else []
    rows = _run(config, QuerySpec(measures=measures, dimensions=[dim_name],
                                  order_by=order_by, limit=limit))
    out: list[str] = []
    for r in rows:
        v = r.get(dim_name)
        if v is not None and str(v) not in out:
            out.append(str(v))
    return out


def _filter_spec(f) -> dict[str, Any]:
    """ExecutiveFilter → the frontend FilterSchema contract."""
    spec: dict[str, Any] = {"id": f.id, "field": f.field, "label": f.label, "type": f.type}
    if f.options:
        spec["options"] = f.options
    if f.reasons:
        spec["reasons"] = f.reasons
    spec["score"] = f.score
    spec["tier"] = f.tier
    return spec


def _slug(name: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")
