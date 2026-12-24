"""
Communication Studio API (Phase 19).

The intent-driven generation surface. Two endpoints, both flowing through the
deterministic backbone — the LLM only refines prose downstream, never planning:

  POST /api/studio/plan      prompt + dataset → CommunicationIntent + CommunicationPlan
                             (fast, no generation — powers the live "this is how I read
                             your prompt" preview and the auto-filled controls)

  POST /api/studio/generate  prompt + dataset (+ optional control overrides) → runs the
                             existing generate_*_from_df pipeline with the planned knobs,
                             persists + hot-registers, returns the new surface id + plan.

Control overrides let the studio's right-panel edits win over the parsed intent without
re-typing the prompt (surface/audience/archetype/density/theme). Planning stays
deterministic and observable.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.generate import (
    _load_df,
    _persist_and_register,
    _persist_and_register_presentation,
)
from communication_planner import CommunicationPlan, plan_communication
from database import get_db
from schema_assembler.memo_builder import build_executive_memo
from intent_engine import CommunicationIntent, parse_communication_intent
from intent_engine.models import (
    ARCHETYPES, DENSITIES, SURFACES,
)
from schema_assembler.pipeline import (
    generate_dashboard_from_df,
    generate_presentation_from_df,
)
from semantic_parser.parser import run_semantic_parse
from suggestion_engine import suggest
from surface_planner import plan_surface

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/studio", tags=["studio"])

_MEMO_DIR = Path(__file__).parent.parent / "data" / "memos"


def _persist_and_register_memo(schema: dict[str, Any]) -> None:
    """Write the memo JSON to disk and hot-register it for immediate GET access."""
    try:
        _MEMO_DIR.mkdir(parents=True, exist_ok=True)
        (_MEMO_DIR / f"{schema['memoId']}.json").write_text(
            json.dumps(schema, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        logger.warning("Memo persistence failed (non-fatal): %s", exc)
    try:
        from api.memos import _REGISTRY as _MEMO_REGISTRY
        _MEMO_REGISTRY[schema["memoId"]] = schema
    except Exception as exc:
        logger.warning("Memo registry update failed (non-fatal): %s", exc)


# ── Request models ──────────────────────────────────────────────────────────────

class StudioControls(BaseModel):
    """Right-panel overrides — any field set here wins over the parsed intent."""
    surface: str | None = None
    archetype: str | None = None       # "" or "auto" clears the override (data decides)
    density: str | None = None
    theme: str | None = None


class StudioPlanRequest(BaseModel):
    prompt: str = ""
    dataset_id: uuid.UUID
    controls: StudioControls | None = None


class StudioGenerateRequest(StudioPlanRequest):
    pass


# ── Intent ⊕ controls → effective intent ────────────────────────────────────────

def _apply_controls(intent: CommunicationIntent, c: StudioControls | None) -> CommunicationIntent:
    """Overlay explicit control selections onto the parsed intent, validating enums.
    Returns a new intent; records overridden fields in `matched` as 'control'."""
    if not c:
        return intent
    data = intent.model_dump()
    matched = dict(intent.matched)

    def _set(field: str, value: str | None, allowed: tuple[str, ...]) -> None:
        if value is None:
            return
        v = value.strip().lower()
        if v in allowed:
            data[field] = v
            matched[field] = "control"

    _set("surface", c.surface, SURFACES)
    _set("density", c.density, DENSITIES)
    if c.archetype is not None:
        a = c.archetype.strip().lower()
        if a in ("", "auto", "none"):
            data["archetype"] = None
            matched.pop("archetype", None)
        elif a in ARCHETYPES:
            data["archetype"] = a
            matched["archetype"] = "control"
    if c.theme is not None and c.theme.strip():
        # theme isn't an intent field; carried via a sentinel the planner reads through matched
        matched["theme"] = c.theme.strip()

    data["matched"] = matched
    return CommunicationIntent(**data)


def _plan_for(intent: CommunicationIntent, metadata: Any, controls: StudioControls | None) -> CommunicationPlan:
    plan = plan_communication(intent, metadata)
    # An explicit theme control overrides the audience-derived theme.
    if controls and controls.theme and controls.theme.strip():
        plan.theme = controls.theme.strip()
        plan.rationale.append(f"Theme set by control → {plan.theme}")
    return plan


# ── Endpoints ────────────────────────────────────────────────────────────────────

@router.post("/plan", response_model=dict[str, Any])
async def studio_plan(req: StudioPlanRequest, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Parse the prompt and resolve a plan against the dataset — no generation."""
    dataset, df = await _load_df(req.dataset_id, db)
    metadata = run_semantic_parse(df, dataset.columns_metadata or [], dataset_id=str(req.dataset_id))

    intent = _apply_controls(parse_communication_intent(req.prompt), req.controls)
    plan = _plan_for(intent, metadata, req.controls)
    suggestions = suggest(intent, metadata)
    design = plan_surface(intent, plan, metadata)

    return {
        "intent": intent.model_dump(),
        "plan": plan.model_dump(),
        "suggestions": [s.model_dump() for s in suggestions],
        "design": design.model_dump(),
        "dataset": {
            "id": str(req.dataset_id),
            "name": dataset.original_filename,
            "measures": [m.column for m in metadata.measures],
            "dimensions": [d.column for d in metadata.dimensions],
            "forecastReady": bool(metadata.time_series and metadata.time_series.is_forecast_ready),
        },
    }


@router.post("/generate", response_model=dict[str, Any], status_code=201)
async def studio_generate(req: StudioGenerateRequest, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    """Plan, then generate the chosen surface through the existing deterministic pipeline."""
    dataset, df = await _load_df(req.dataset_id, db)
    metadata = run_semantic_parse(df, dataset.columns_metadata or [], dataset_id=str(req.dataset_id))

    intent = _apply_controls(parse_communication_intent(req.prompt), req.controls)
    plan = _plan_for(intent, metadata, req.controls)
    design = plan_surface(intent, plan, metadata)

    stats = None
    if plan.surface == "memo":
        schema = build_executive_memo(
            df, metadata, str(req.dataset_id),
            verbosity=plan.verbosity, theme=plan.theme, focus_columns=plan.focus_columns,
            archetype_override=plan.archetype_override, audience=plan.audience, accent=design.accent_hex,
        )
        _persist_and_register_memo(schema)
        surface_id = schema["memoId"]
        route = f"/memo/{surface_id}"
    elif plan.surface == "dashboard":
        schema, stats = await generate_dashboard_from_df(
            df=df,
            columns_metadata=dataset.columns_metadata or [],
            dataset_id=str(req.dataset_id),
            user_intent=plan.user_intent,
            verbosity=plan.verbosity,
            theme=plan.theme,
            focus_columns=plan.focus_columns,
        )
        _persist_and_register(schema)
        surface_id = schema["dashboardId"]
        route = f"/dashboard/{surface_id}"
    else:
        schema, stats = await generate_presentation_from_df(
            df=df,
            columns_metadata=dataset.columns_metadata or [],
            dataset_id=str(req.dataset_id),
            user_intent=plan.user_intent,
            verbosity=plan.verbosity,
            theme=plan.theme,
            archetype_override=plan.archetype_override,
        )
        _persist_and_register_presentation(schema)
        surface_id = schema["presentationId"]
        route = f"/presentation/{surface_id}"

    logger.info("Studio generated %s '%s' (archetype=%s, verbosity=%s)",
                plan.surface, surface_id, plan.archetype_override, plan.verbosity)

    # v1.2 Task 5 — prompt vs dataset validation. Never silently substitute a domain the prompt
    # didn't ask for: tell the user which requested business concept wasn't found and what this
    # dataset offers instead.
    from studio_semantic import validate_prompt_alignment
    prompt_validation = validate_prompt_alignment(
        req.prompt, [m.column for m in metadata.measures])

    return {
        "surface": plan.surface,
        "id": surface_id,
        "route": route,
        "intent": intent.model_dump(),
        "plan": plan.model_dump(),
        "design": design.model_dump(),
        "stats": stats.model_dump() if hasattr(stats, "model_dump") else None,
        "generated_at": datetime.utcnow().isoformat(),
        "promptValidation": prompt_validation,
    }
