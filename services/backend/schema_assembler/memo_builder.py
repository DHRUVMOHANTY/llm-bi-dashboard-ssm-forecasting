"""
Executive memo builder (Phase 19 · multi-surface).

A third output surface — a one-page narrative brief — generated from the SAME cognition
layer as dashboards and decks: findings → archetype → prioritised KPIs / insights /
recommendations / outlook. No slides, no grid: a structured document. Deterministic;
prose can be LLM-enriched later behind the same schema.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd

from schema_assembler.cognition import CognitionProfile, get_profile
from schema_assembler.data_computer import compute_kpi_data
from schema_assembler.narrative_planner import extract_findings, resolve_archetype
from schema_assembler.presentation_builder import (
    _REC_DESCRIPTIONS, _REC_TITLES, _detect_currency, _format_kpi_value,
    _pres_theme, safe_dataset_slug,
)
from semantic_parser.models import SemanticMetadata


def _human(col: str) -> str:
    return col.replace("_", " ").title()


def _is_per_unit_avg(name: str) -> bool:
    """Per-unit average (Average Value per Unit) — operational, demoted out of headline figures."""
    n = (name or "").lower()
    return "per unit" in n and any(w in n for w in ("average", "avg", "value", "price"))


def _trim(text: str, limit: int = 140) -> str:
    """A concise title from a full sentence (first sentence, capped)."""
    text = (text or "").strip()
    head = text.split(". ")[0].rstrip(".")
    return (head[:limit] + "…") if len(head) > limit else head


def _insight_severity(ins) -> str:
    """Map an ExecutiveInsight polarity to the memo highlight severity vocabulary."""
    pol = getattr(ins, "polarity", "neutral")
    return {"positive": "positive", "negative": "warning"}.get(pol, "info")


def _business_context_from_adapter(adapter) -> dict | None:
    """Assemble additive, read-only business-context traceability using ONLY the Narrative
    Adapter's public interfaces (Phase 54B) — pack + domain confidence, resolved KPIs (KPI
    traceability), business rules, relationships, and the per-object lineage each carries.

    Returns ``None`` when the adapter is absent, disabled or unavailable (feature-flag OFF), so the
    memo schema is byte-identical to the pre-wiring path. Memo generation consumes the adapter's
    public interfaces only (duck-typed — no hard EKL import); it never touches the context object's
    internals, changes no memo content, recommendation or ordering, applies no heuristic and calls
    no LLM. It only surfaces authored business context alongside the unchanged memo."""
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


def _bundle_outlook(bundle) -> str | None:
    """The shared ForecastNarrative for the lead metric → the memo's Outlook (Phase 28 S6)."""
    if bundle is None:
        return None
    fns = getattr(bundle, "forecast_narratives", None) or {}
    if not fns:
        return None
    insights = getattr(bundle, "insights", None) or []
    lead = insights[0].metric if insights and hasattr(insights[0], "metric") else None
    key = lead if lead in fns else next(iter(fns), None)
    if key is None:
        return None
    n = fns[key]
    parts = [getattr(n, "headline", ""), getattr(n, "base_case", ""),
             getattr(n, "confidence_statement", "")]
    return " ".join(p for p in parts if p) or None


def build_executive_memo(
    df: pd.DataFrame,
    metadata: SemanticMetadata,
    dataset_id: str,
    verbosity: str = "medium",
    theme: str | None = None,
    focus_columns: list[str] | None = None,
    archetype_override: str | None = None,
    audience: str | None = None,
    accent: str = "#a78bfa",
    bundle: Any | None = None,
    plan: Any | None = None,
    adapter: Any | None = None,
    metric: str | None = None,
) -> dict[str, Any]:
    """Build a complete MemoSchema dict. Mirrors the deterministic backbone: the planner's
    findings/archetype drive the framing; focus leads the metrics.

    Phase 28: when a shared AnalyticsBundle / AnalysisPlan is supplied, the memo's narrative —
    archetype, highlights (insights), recommendations, and outlook — comes from THEM rather than
    a memo-specific re-analysis, so the memo tells the identical story as the dashboard and deck.

    ``adapter`` — an optional Phase 54B Narrative Adapter (feature-flagged; default ``None``). When
    supplied and available, its authored business context is attached to the schema as read-only
    traceability ONLY; it does NOT change any memo content, metric, highlight, recommendation,
    ordering or wording. When omitted or disabled the schema is byte-identical to the pre-54G output.

    ``metric`` — RFC-001 (Rendering Coherence Audit, Repair Priority Item 1): the canonical,
    already-selected executive headline (``ca.metric``), passed through to
    ``decision_layer.decision_layer_block`` so the memo's decisionLayer forecast outlook agrees
    with the memo's own headline text. Default ``None`` — byte-identical to pre-RFC-001 behavior.
    """
    profile: CognitionProfile = get_profile(verbosity)
    industry = metadata.industry_hint or "Business"
    today = datetime.utcnow().strftime("%B %d, %Y")

    findings = extract_findings(df, metadata)
    # The bundle's archetype wins so all surfaces agree (Phase 28 / consistency).
    bundle_archetype = getattr(bundle, "archetype_id", None) if bundle is not None else None
    archetype = resolve_archetype(bundle_archetype or archetype_override, findings, metadata)
    top = findings[0] if findings else None

    # ── Metrics ────────────────────────────────────────────────────────────────
    # Phase 29A.4: board figures come from the canonical Figure Registry (one computation,
    # shared by every surface). The memo NEVER computes its own YoY here — that was the source
    # of the +0.2% (memo) vs +30.8% (narrative) contradiction. Legacy path only when no registry.
    registry = getattr(bundle, "figures", None) if bundle is not None else None
    ccy = _detect_currency(df, metadata)  # Phase 34 (D3): currency from data, default USD
    metrics: list[dict[str, Any]] = []
    if registry is not None and getattr(registry, "figures", None):
        # Strategic-first ordering: the insights are already importance-ranked (Phase 27 S4).
        insight_order = [getattr(i, "metric", "") for i in (getattr(bundle, "insights", None) or [])]
        ordered_metrics = [m for m in insight_order if registry.get(m) is not None]
        ordered_metrics += [m for m in registry.figures if m not in ordered_metrics]
        # AVU demotion (FIX 4): drop per-unit averages from the memo metric table whenever a
        # real metric exists, so "Average Value per Unit" is never a headline figure.
        if any(not _is_per_unit_avg(m) for m in ordered_metrics):
            ordered_metrics = [m for m in ordered_metrics if not _is_per_unit_avg(m)]
        for m in ordered_metrics[: max(3, profile.insight_count)]:
            fig = registry.get(m)
            if fig is None or fig.value is None:
                continue
            metrics.append({
                "label": fig.metric,
                "value": _format_kpi_value(fig.value, fig.value_format, ccy),
                "change": fig.delta_pct,
                "format": fig.value_format,
                "timeframe": fig.period,          # explicit: "YoY" (Phase 29A.6)
                "figureId": fig.id,               # the canonical reference (Phase 29A)
            })
    else:
        focus_set = [c for c in (focus_columns or []) if c]
        by_col = {m.column: m for m in metadata.measures}
        candidates = [m for m in metadata.measures if m.is_kpi_candidate] or list(metadata.measures)
        if focus_set:
            fm = [by_col[c] for c in focus_set if c in by_col]
            fcols = {m.column for m in fm}
            ordered = fm + [m for m in candidates if m.column not in fcols]
        else:
            ordered = candidates
        for m in ordered[: max(3, profile.kpi_count)]:
            cd = compute_kpi_data(df, m, metadata)
            metrics.append({
                "label": m.suggested_title,
                "value": _format_kpi_value(cd.value or 0.0, m.format_hint.value, ccy),
                "change": cd.changePercent,
                "format": m.format_hint.value,
            })

    # ── Executive summary paragraph ────────────────────────────────────────────
    ts = metadata.time_series
    span = f"over the last {ts.date_range_days // 30} months" if ts and ts.date_range_days else "across the dataset"
    parts = [archetype.frame.rstrip(".") + "."]
    if top:
        # Lead with the analyst-voiced sentence for the headline finding. Use detail (the full
        # sentence) NOT title — printing both said the same metric twice ("X up 17%. X moved +17%.").
        lead = (top.detail or top.title or "").rstrip(".")
        if lead:
            parts.append(lead + ".")
    parts.append(f"The read below is drawn from {metadata.row_count:,} records {span}.")
    summary = " ".join(parts)

    insight_n = max(3, profile.insight_count)

    # ── Highlights — bundle insights when shared, else the memo's own findings ──
    if bundle is not None and getattr(bundle, "insights", None):
        highlights = [
            {"title": _trim(i.observation),
             "detail": (i.driver or i.impact or getattr(i, "recommendation", None) or ""),
             "severity": _insight_severity(i)}
            for i in bundle.insights[:insight_n]
        ]
    else:
        highlights = [
            {"title": f.title, "detail": f.detail, "severity": f.severity}
            for f in findings[:insight_n]
        ]

    # ── Recommendations — from the Recommendation Engine when shared (S8) ───────
    if plan is not None and getattr(plan, "recommendations", None):
        recommendations = [
            {"title": _trim(r.action), "detail": f"{r.rationale} {r.expected_impact}".strip(),
             "urgency": getattr(r, "urgency", "medium")}
            for r in plan.recommendations[:4]
        ]
    else:
        recommendations = []
        seen: set[str] = set()
        seen_cols: set[str] = set()
        for sig in metadata.narrative_signals:
            st = sig.signal_type.value
            # One recommendation per COLUMN, not per signal type. A single metric that trips
            # several signals (growth_leader + bottom_performer + outlier) must not yield
            # contradictory advice ("Accelerate Revenue Growth" AND "Fix Revenue Underperformance");
            # the first (strongest) signal for that column wins.
            if st in _REC_TITLES and st not in seen and sig.column not in seen_cols:
                col_h = _human(sig.column)
                recommendations.append({
                    "title": _REC_TITLES[st].format(col=col_h),
                    "detail": _REC_DESCRIPTIONS[st].format(col=col_h),
                })
                seen.add(st)
                seen_cols.add(sig.column)
            if len(recommendations) >= 4:
                break

    # ── Outlook — the shared ForecastNarrative when present, else a forecast note ─
    outlook: str | None = _bundle_outlook(bundle)
    if outlook is None:
        has_forecast = bool(metadata.forecast_candidates and ts and ts.is_forecast_ready)
        if has_forecast:
            fc = metadata.forecast_candidates[0]
            outlook = (
                f"{_human(fc.column)} is forecast-ready — the Mamba model projects the trend "
                f"forward {fc.suggested_horizon} periods. Treat that projection as the baseline to manage against."
            )

    subtitle = f"{industry} · Prepared {today}"
    if audience and audience.lower() not in ("general", ""):
        subtitle += f" · {audience.title()} review"

    schema = {
        "memoId": f"memo-{safe_dataset_slug(dataset_id)}-{profile.level}",
        "datasetId": dataset_id,
        "type": "memo",
        "title": f"{archetype.narrative_title}",
        "subtitle": subtitle,
        "audience": audience,
        "archetype": archetype.id,
        "themeId": _pres_theme(metadata.industry_hint, theme),
        "accent": accent,
        "generatedAt": datetime.utcnow().isoformat(),
        "summary": summary,
        "metrics": metrics,
        "highlights": highlights,
        "recommendations": recommendations,
        "outlook": outlook,
        "footer": f"Prepared by AI Analytics · {industry} · {today}",
    }
    # Phase 29B.4: lead with the decision-first layer (Executive Summary → Drivers → Risks →
    # Recommendations → Forecast); the metrics table is demoted below. Consumes the shared bundle.
    if bundle is not None:
        from decision_layer import decision_layer_block
        schema["decisionLayer"] = decision_layer_block(bundle, metric=metric)

    # Phase 31.2 S6: a board-ready briefing — six reasoned sections (Observation→Explanation→
    # Implication) composed from the InsightGraph. The metrics table becomes supporting evidence.
    graph = getattr(bundle, "insight_graph", None) if bundle is not None else None
    if graph is not None:
        from insight_graph import compose_memo
        memo_prose = compose_memo(graph)
        schema["sections"] = memo_prose["sections"]
        schema["wordCount"] = memo_prose["wordCount"]

    # Phase 29A.2: emit the rendered-figure manifest from the figureIds stamped on the metrics.
    if registry is not None:
        from intelligence_layer import stamp_rendered_figures
        stamp_rendered_figures(schema, registry)

    # 54G wiring: attach adapter-sourced business context (additive; None → byte-identical).
    # Computed after the whole memo schema is assembled, so it can never influence a metric,
    # highlight, recommendation, section or ordering. Read-only lineage/traceability only.
    business_ctx = _business_context_from_adapter(adapter)
    if business_ctx is not None:
        schema["businessContext"] = business_ctx

    # 55F wiring: attach scoped, metric-specific authored memo enrichment (additive; None →
    # byte-identical). Computed after the schema is fully assembled, so it can never influence any
    # metric, highlight, recommendation, section, ordering or quality score. Lazy import for
    # consistency with 55E and 55D.
    if adapter is not None:
        try:
            from narrative_enrichment import enrich_memo_schema as _enrich_memo  # noqa: PLC0415
            _primary_metric = metrics[0]["label"] if metrics else None
            schema = _enrich_memo(schema, adapter, metric=_primary_metric)
        except Exception:
            pass

    return schema
