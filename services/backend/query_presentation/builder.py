"""
Query-driven presentation generation (Phase 20.5, slice 4; spec req #4).

Generates the existing PresentationSchema from the semantic runtime by feeding the
mature narrative engine a synthesized ``(df, SemanticMetadata)`` — so findings,
archetype selection, slide planning, pacing, and visual-intent all run unchanged.
This is the metric-aware narrative surface: additive measures drive the KPI/stat/chart
numbers correctly, ratios reason through the metric-aware narrative signals.

As a top-end touch, the forecast slide is upgraded with a *real* connector-backed
Mamba SSM projection (not just history), reusing the Phase 20.5 forecasting engine.
"""

from __future__ import annotations

from typing import Any

from data_connectors.models import ConnectionConfig
from schema_assembler.presentation_builder import build_presentation_skeleton

from .metadata_adapter import build_frame_and_metadata


def build_query_presentation(
    config: ConnectionConfig,
    verbosity: str = "medium",
    theme: str | None = None,
    archetype_override: str | None = None,
    time_grain: str = "month",
    focus_measures: list[str] | None = None,
    focus_dimensions: list[str] | None = None,
    bundle: "Any | None" = None,
    plan: "Any | None" = None,
    adapter: "Any | None" = None,
    metric: "str | None" = None,
) -> dict[str, Any]:
    """Build a PresentationSchema dict for a connected source via the semantic runtime.

    The optional ``bundle`` (Phase 26 AnalyticsBundle) and ``plan`` (Phase 27 AnalysisPlan) are
    forwarded to ``build_presentation_skeleton`` so cross-surface calls share the same arc,
    insights, and recommendations (Phase 28).

    ``adapter`` — the Phase 54B Narrative Adapter (Phase 59A: previously omitted from the
    presentation path, causing the presentation to be the only surface without EKL business
    context). When supplied and available, business context is attached as additive traceability
    only; it does not change any slide content, ordering, or figures.

    ``metric`` — RFC-001: the canonical executive headline (``ca.metric``), forwarded unchanged to
    ``build_presentation_skeleton``. Default ``None`` — byte-identical to pre-RFC-001 behavior.
    """
    df, metadata, archetype_id = build_frame_and_metadata(
        config, time_grain=time_grain,
        focus_measures=focus_measures, focus_dimensions=focus_dimensions,
    )
    schema = build_presentation_skeleton(
        df, metadata, dataset_id=str(metadata.dataset_id or "semantic"),
        verbosity=verbosity, theme=theme,
        archetype_override=archetype_override or archetype_id,
        bundle=bundle, plan=plan, metric=metric,
    )
    schema["source"] = {"semantic": True}

    # Phase 59A: wire the Narrative Adapter to the presentation (was missing before this phase).
    # Attach business context as additive traceability, byte-identical when adapter is disabled.
    if adapter is not None and getattr(adapter, "is_available", False):
        try:
            domain = adapter.business_domain()
            expl = adapter.explainability()
            schema["businessContext"] = {
                "source": "narrative_adapter",
                "domain": domain.to_dict() if domain else None,
                "resolvedKpis": [k.to_dict() for k in adapter.resolved_kpis()],
                "businessRules": [r.to_dict() for r in adapter.business_rules()],
                "relationships": [r.to_dict() for r in adapter.relationships()],
                "explainability": expl.to_dict() if expl else None,
                "confidence": adapter.confidence(),
            }
        except Exception:
            pass

    # 55D wiring: attach scoped, metric-specific authored story enrichment (additive; None →
    # byte-identical). Lazy import for consistency with other enrichment consumers.
    if adapter is not None:
        try:
            from narrative_enrichment import enrich_storyplan_schema as _enrich_pres  # noqa: PLC0415
            schema = _enrich_pres(schema, adapter)
        except Exception:
            pass

    return schema


async def build_query_presentation_with_forecast(
    config: ConnectionConfig,
    verbosity: str = "medium",
    theme: str | None = None,
    archetype_override: str | None = None,
    time_grain: str = "month",
    focus_measures: list[str] | None = None,
    focus_dimensions: list[str] | None = None,
) -> dict[str, Any]:
    """Phase 29A.4 — path unification: every presentation route now consumes the shared
    Intelligence Layer (one bundle, one plan, one Figure Registry). The forecast slide reads the
    canonical lead forecast from the registry; there is NO independent forecast rerun anymore.
    """
    from intelligence_layer import build_semantic_intelligence

    intel = await build_semantic_intelligence(config, prompt=None, time_grain=time_grain)
    return build_query_presentation(
        config, verbosity=verbosity, theme=theme,
        archetype_override=archetype_override or getattr(intel.bundle, "archetype_id", None),
        time_grain=time_grain, focus_measures=focus_measures, focus_dimensions=focus_dimensions,
        bundle=intel.bundle, plan=intel.plan,
    )
