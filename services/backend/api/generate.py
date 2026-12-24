"""
POST /api/generate/dashboard
POST /api/generate/presentation

Full AI pipeline endpoints:
  1. Load dataset from DB → parse stored file
  2. Run schema assembler pipeline (semantic parse → compute → transformer → assemble → validate)
  3. Persist generated dashboard to data/dashboards/ and hot-register it
  4. Return schema + GenerationStats

The transformer is optional — if unavailable, a complete schema is returned using
deterministic fallback text (stats.fallback_used=True, schema is structurally valid).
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

from database import get_db
from dataset_parser.parser import parse_file
from models.dataset import Dataset
from schema_assembler.models import (
    GeneratedDashboardResponse,
    GeneratedPresentationResponse,
)
from schema_assembler.pipeline import (
    generate_dashboard_from_df,
    generate_presentation_from_df,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/generate", tags=["generate"])

_DASHBOARD_DIR = Path(__file__).parent.parent / "data" / "dashboards"
_PRESENTATION_DIR = Path(__file__).parent.parent / "data" / "presentations"

_VALID_VERBOSITY = frozenset({"minimal", "medium", "detailed"})


# ── Request model ─────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    dataset_id: uuid.UUID
    user_intent: str | None = None
    verbosity: str = "medium"
    theme: str | None = None


# ── Shared helpers ─────────────────────────────────────────────────────────────

async def _load_df(dataset_id: uuid.UUID, db: AsyncSession):
    """Load a Dataset from DB and return (dataset, DataFrame)."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, f"Dataset '{dataset_id}' not found")
    if dataset.status != "ready" or not dataset.file_path:
        raise HTTPException(400, "Dataset not ready — upload may still be processing")

    import aiofiles  # noqa: PLC0415 — deferred to avoid top-level dependency in tests
    async with aiofiles.open(dataset.file_path, "rb") as f:
        content = await f.read()

    df = parse_file(content, dataset.original_filename)
    return dataset, df


def _persist_and_register(schema: dict[str, Any]) -> None:
    """
    Write the generated dashboard JSON to disk and hot-register it in the in-memory
    registry so it is immediately available via GET /api/dashboard/{id}.
    Non-fatal — a write failure does not prevent returning the response.
    """
    try:
        _DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
        path = _DASHBOARD_DIR / f"{schema['dashboardId']}.json"
        path.write_text(
            json.dumps(schema, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        logger.info("Dashboard persisted: %s", path)
    except Exception as exc:
        logger.warning("Dashboard persistence failed (non-fatal): %s", exc)

    # Hot-register into the in-memory dict without restarting
    try:
        from api.dashboard import _REGISTRY  # module-level singleton
        _REGISTRY[schema["dashboardId"]] = schema
    except Exception as exc:
        logger.warning("Live dashboard registry update failed (non-fatal): %s", exc)


def _persist_and_register_presentation(schema: dict[str, Any]) -> None:
    """Write presentation to disk and hot-register for immediate GET access."""
    try:
        _PRESENTATION_DIR.mkdir(parents=True, exist_ok=True)
        path = _PRESENTATION_DIR / f"{schema['presentationId']}.json"
        path.write_text(
            json.dumps(schema, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        logger.info("Presentation persisted: %s", path)
    except Exception as exc:
        logger.warning("Presentation persistence failed (non-fatal): %s", exc)

    try:
        from api.presentations import _REGISTRY as _PRES_REGISTRY
        _PRES_REGISTRY[schema["presentationId"]] = schema
    except Exception as exc:
        logger.warning("Presentation registry update failed (non-fatal): %s", exc)


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/dashboard", response_model=GeneratedDashboardResponse, status_code=201)
async def generate_dashboard(
    req: GenerateRequest,
    db: AsyncSession = Depends(get_db),
) -> GeneratedDashboardResponse:
    """
    Generate a full DashboardSchema from an uploaded dataset.

    Pipeline: semantic parse → widget data compute → transformer inference
              → schema assembly → validation → persist + register → response

    The transformer is optional. If unavailable, deterministic fallback text is used
    and the schema is still fully valid (stats.fallback_used=True).

    The generated dashboard is immediately accessible via GET /api/dashboard/{dashboardId}.
    """
    if req.verbosity not in _VALID_VERBOSITY:
        raise HTTPException(400, f"verbosity must be one of: {sorted(_VALID_VERBOSITY)}")

    dataset, df = await _load_df(req.dataset_id, db)

    schema, stats = await generate_dashboard_from_df(
        df=df,
        columns_metadata=dataset.columns_metadata or [],
        dataset_id=str(req.dataset_id),
        user_intent=req.user_intent,
        verbosity=req.verbosity,
        theme=req.theme,
    )

    _persist_and_register(schema)

    return GeneratedDashboardResponse(
        dashboardId=schema["dashboardId"],
        dataset_id=str(req.dataset_id),
        generated_at=datetime.utcnow().isoformat(),
        schema=schema,
        stats=stats,
    )


@router.post("/presentation", response_model=GeneratedPresentationResponse, status_code=201)
async def generate_presentation(
    req: GenerateRequest,
    db: AsyncSession = Depends(get_db),
) -> GeneratedPresentationResponse:
    """
    Generate a full PresentationSchema from an uploaded dataset.

    Pipeline: semantic parse → slide data compute → transformer inference
              → slide assembly → validation → response

    Verbosity controls slide count:
      minimal  → hero + kpi + 1 chart (3 slides)
      medium   → + forecast + insights (5-6 slides)
      detailed → + narrative + recommendations + summary (8-9 slides)

    The transformer is optional — falls back to deterministic text if unavailable.
    """
    if req.verbosity not in _VALID_VERBOSITY:
        raise HTTPException(400, f"verbosity must be one of: {sorted(_VALID_VERBOSITY)}")

    dataset, df = await _load_df(req.dataset_id, db)

    schema, stats = await generate_presentation_from_df(
        df=df,
        columns_metadata=dataset.columns_metadata or [],
        dataset_id=str(req.dataset_id),
        user_intent=req.user_intent,
        verbosity=req.verbosity,
        theme=req.theme,
    )

    _persist_and_register_presentation(schema)

    return GeneratedPresentationResponse(
        presentationId=schema["presentationId"],
        dataset_id=str(req.dataset_id),
        generated_at=datetime.utcnow().isoformat(),
        schema=schema,
        stats=stats,
    )
