"""
Semantic Communication Studio API (Phase 20.5, slice 5; spec req #6).

The studio, now sourced from the semantic runtime. The prompt resolves against a
connected source's business vocabulary (Revenue, Margin, Customers, Region) rather
than CSV columns, and generation flows through the unified query-driven builders.
Generated surfaces are persisted into the SAME registries the CSV pipeline uses, so
the existing /dashboard/{id}, /presentation/{id}, /memo/{id} viewers render them.

  POST /api/studio/semantic/entities  config → askable vocabulary (for the prompt UI)
  POST /api/studio/semantic/plan      config + prompt → intent + resolved focus + surface
  POST /api/studio/semantic/generate  config + prompt → generate + persist a semantic surface
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from api.generate import _persist_and_register, _persist_and_register_presentation
from api.studio import StudioControls, _apply_controls, _persist_and_register_memo
from communication_planner.planner import _AUDIENCE_THEME
from data_connectors import ConnectorError
from data_connectors.models import ConnectionConfig
from intent_engine import parse_communication_intent
from metric_engine.models import Additivity
from query_dashboard import build_query_dashboard
from query_presentation import build_query_presentation_with_forecast
from query_presentation.metadata_adapter import build_frame_and_metadata
from runtime_query_engine import default_engine
from schema_assembler.memo_builder import build_executive_memo
from semantic_cognition_adapter.selectors import primary_time_dimension
from studio_semantic import SemanticEntities, resolve_semantic_focus

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/studio/semantic", tags=["studio-semantic"])


class SemanticStudioRequest(BaseModel):
    config: ConnectionConfig
    prompt: str = ""
    controls: StudioControls | None = None
    time_grain: str = "month"


# ── vocabulary ────────────────────────────────────────────────────────────────────

@router.post("/entities", response_model=SemanticEntities)
def entities(config: ConnectionConfig) -> SemanticEntities:
    """The business vocabulary a user can prompt against for this source."""
    try:
        bundle = default_engine.get_bundle(config)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc
    model, catalog = bundle.model, bundle.catalog
    additive, ratios = [], []
    for m in model.all_measures():
        d = catalog.get(m.name)
        (ratios if d and d.additivity is Additivity.NON_ADDITIVE else additive).append(m.name)
    time_dim = primary_time_dimension(model)
    return SemanticEntities(
        source_name=model.name,
        entities=[e.name for e in model.entities],
        measures=additive, ratios=ratios,
        dimensions=[d.name for d in model.all_dimensions()],
        time_dimension=time_dim, forecastable=bool(time_dim),
    )


# ── plan ──────────────────────────────────────────────────────────────────────────

def _resolve(req: SemanticStudioRequest):
    bundle = default_engine.get_bundle(req.config)
    intent = _apply_controls(parse_communication_intent(req.prompt), req.controls)
    focus = resolve_semantic_focus(req.prompt, bundle.model, bundle.catalog)
    theme = (req.controls.theme if req.controls and req.controls.theme else None) \
        or _AUDIENCE_THEME.get(intent.audience)
    grain = focus.time_grain or req.time_grain
    return bundle, intent, focus, theme, grain


@router.post("/plan", response_model=dict[str, Any])
def semantic_plan(req: SemanticStudioRequest) -> dict[str, Any]:
    """Parse the prompt and resolve focus against the model — no generation."""
    try:
        bundle, intent, focus, theme, grain = _resolve(req)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {
        "intent": intent.model_dump(),
        "focus": focus.model_dump(),
        "surface": intent.surface,
        "verbosity": intent.density,
        "theme": theme,
        "archetype": intent.archetype,
        "time_grain": grain,
        "source": bundle.model.name,
    }


# ── generate ────────────────────────────────────────────────────────────────────────

@router.post("/generate", response_model=dict[str, Any], status_code=201)
async def semantic_generate(req: SemanticStudioRequest) -> dict[str, Any]:
    """Generate + persist a semantic surface; returns the id + route the viewer uses."""
    try:
        _bundle, intent, focus, theme, grain = _resolve(req)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc

    surface = intent.surface
    if surface == "dashboard":
        dash_params = dict(
            theme=theme, verbosity=intent.density, time_grain=grain,
            focus_measures=focus.measures, focus_dimensions=focus.dimensions,
            prompt=req.prompt,
        )
        from query_dashboard.forecast_enrich import forecasts_for
        forecasts = await forecasts_for(req.config, time_grain=grain)
        schema = build_query_dashboard(req.config, forecasts=forecasts, **dash_params)
        # Register config + params so interactive filtering can recompute (slice 3).
        from api.dashboard import register_semantic_dashboard
        register_semantic_dashboard(schema, req.config, dash_params)
        sid, route = schema["dashboardId"], f"/dashboard/{schema['dashboardId']}"
    elif surface == "memo":
        df, metadata, archetype_id = build_frame_and_metadata(
            req.config, time_grain=grain,
            focus_measures=focus.measures, focus_dimensions=focus.dimensions)
        schema = build_executive_memo(
            df, metadata, str(metadata.dataset_id or "semantic"),
            verbosity=intent.density, theme=theme, focus_columns=focus.measures,
            archetype_override=intent.archetype or archetype_id, audience=intent.audience,
        )
        _persist_and_register_memo(schema)
        sid, route = schema["memoId"], f"/memo/{schema['memoId']}"
    else:
        schema = await build_query_presentation_with_forecast(
            req.config, verbosity=intent.density, theme=theme,
            archetype_override=intent.archetype, time_grain=grain,
            focus_measures=focus.measures, focus_dimensions=focus.dimensions,
        )
        _persist_and_register_presentation(schema)
        sid, route = schema["presentationId"], f"/presentation/{schema['presentationId']}"

    logger.info("Semantic studio generated %s '%s' (focus=%s)", surface, sid, focus.measures)
    return {
        "surface": surface, "id": sid, "route": route,
        "intent": intent.model_dump(), "focus": focus.model_dump(),
        "theme": theme, "generated_at": datetime.utcnow().isoformat(),
    }
