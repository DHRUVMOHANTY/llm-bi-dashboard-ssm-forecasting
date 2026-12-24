"""
AI Communication Studio — conversational session API (Phase 21, slice 1).

A stateful, multi-turn surface over the semantic runtime:

  POST /api/studio/session            open a session on a connected source (+ optional first message)
  GET  /api/studio/session/{id}       current session state (turns, artifacts, working plan)
  POST /api/studio/session/{id}/message   one conversational turn → action + reply + artifact

Every turn is deterministic (no LLM yet): the dialogue manager classifies the message
and the orchestrator routes it to the existing builders. Generated surfaces persist into
the same registries the viewers read, so the conversation produces real, openable artifacts.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from data_connectors import ConnectorError
from data_connectors.models import ConnectionConfig, SourceKind
from database import get_db
from models.dataset import Dataset
from studio_session import apply_message, create_session, default_store

router = APIRouter(prefix="/api/studio/session", tags=["studio-session"])


class CreateSessionRequest(BaseModel):
    config: ConnectionConfig
    message: str | None = None          # optional first turn (generate immediately)


class WarmRequest(BaseModel):
    config: ConnectionConfig | None = None
    dataset_id: str | None = None


class MessageRequest(BaseModel):
    text: str


@router.post("")
def open_session(req: CreateSessionRequest) -> dict:
    try:
        session = create_session(req.config)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc

    first = None
    if req.message and req.message.strip():
        first = apply_message(session, req.message.strip()).model_dump()
        default_store.persist(session)

    return {"session": session.public(), "reply": first}


@router.get("")
def list_sessions() -> dict:
    """Recent workspaces for the AI Workspace library (Phase 24 S3).
    Now returns persistent sessions from disk (Phase 24 S2); not just the current process.
    Includes artifact_list so the frontend can link directly to generated surfaces."""
    out = []
    for s in default_store.list()[:20]:
        # Most-recent artifacts first (up to 3) so cards show the primary outputs.
        recent_artifacts = [
            {"id": a.id, "kind": a.kind, "route": a.route, "title": a.title}
            for a in reversed(s.artifacts)
        ][:3]
        out.append({
            "id": s.id, "source_name": s.source_name,
            "turns": len([t for t in s.turns if t.role == "user"]),
            "artifacts": len(s.artifacts),
            "artifact_list": recent_artifacts,
            "surfaces": sorted({a.kind for a in s.artifacts}),
            "updated_at": s.updated_at.isoformat(),
            "title": (s.artifacts[-1].title if s.artifacts else s.source_name),
        })
    return {"sessions": out}


@router.post("/from-dataset/{dataset_id}")
async def open_from_dataset(dataset_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Start a workspace from a SAVED dataset (CSV) — so previously-uploaded files are
    always available in the home without reconnecting (Phase 23). Resolves the dataset's
    file server-side and opens a session on it."""
    dataset = await db.get(Dataset, dataset_id)
    if dataset is None or not dataset.file_path:
        raise HTTPException(404, "Dataset not found or its file is unavailable.")
    config = ConnectionConfig(kind=SourceKind.CSV, file_path=dataset.file_path)
    try:
        session = await run_in_threadpool(create_session, config)
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc
    session.source_name = dataset.name or dataset.original_filename   # friendly label, not the path
    default_store.persist(session)
    return {"session": session.public()}


@router.post("/warm")
async def warm_session(req: WarmRequest, db: AsyncSession = Depends(get_db)) -> dict:
    """Pre-warm the analytics cache for a source so the first Generate call is instant.

    Fires `get_bundle()` in a thread — which builds the semantic model and caches it for
    900s — without creating a session or running any analysis. The frontend calls this as
    a fire-and-forget when the user selects a source. Errors are silently swallowed
    (warming is best-effort; the actual Generate will re-try if the cache is cold)."""
    from runtime_query_engine import default_engine
    try:
        if req.dataset_id:
            did = uuid.UUID(req.dataset_id)
            dataset = await db.get(Dataset, did)
            if dataset and dataset.file_path:
                config = ConnectionConfig(kind=SourceKind.CSV, file_path=dataset.file_path)
                await run_in_threadpool(default_engine.get_bundle, config)
        elif req.config:
            await run_in_threadpool(default_engine.get_bundle, req.config)
    except Exception:
        pass  # warming is best-effort; never fail the caller
    return {"ok": True}


_EMPTY_PANEL = {
    "available": False, "datasetSummary": {}, "recommendedKpis": [],
    "forecastCandidates": [], "suggestedDrivers": [], "businessObjectives": [],
    "supportingMetrics": [],
}


@router.post("/recommendations")
async def preview_recommendations(req: WarmRequest, db: AsyncSession = Depends(get_db)) -> dict:
    """Smart KPI Recommendation Panel BEFORE a session exists.

    The AI Workspace compose screen (Phase 23, `app/studio/page.tsx`) selects a source
    ahead of opening a chat session — this lets the panel render right there, the moment a
    dataset/database is picked, instead of only after a session opens. Same source
    resolution as ``/warm`` (dataset_id or inline config). Runs the (moderately expensive)
    panel build in a thread — `build_recommendation_panel` internally calls `asyncio.run()`,
    which cannot nest inside this endpoint's own running event loop (the exact bug Phase A's
    CI gate hit); `run_in_threadpool` gives it a thread with no running loop, the same
    pattern `open_from_dataset` above already uses for the same reason. Never fatal: any
    resolution/build failure returns the same ``available: false`` shape the builder itself
    returns on failure."""
    from studio_session.recommendations import build_recommendation_panel
    config: ConnectionConfig | None = None
    try:
        if req.dataset_id:
            did = uuid.UUID(req.dataset_id)
            dataset = await db.get(Dataset, did)
            if dataset and dataset.file_path:
                config = ConnectionConfig(kind=SourceKind.CSV, file_path=dataset.file_path)
        elif req.config:
            config = req.config
    except Exception:
        config = None
    if config is None:
        return _EMPTY_PANEL
    try:
        return await run_in_threadpool(build_recommendation_panel, config)
    except Exception:
        return _EMPTY_PANEL


@router.delete("/{session_id}")
def delete_session(session_id: str) -> dict:
    """Hard-delete a session from memory and disk."""
    if default_store.get(session_id) is None:
        raise HTTPException(404, f"Session '{session_id}' not found")
    default_store.delete(session_id)
    return {"deleted": session_id}


@router.get("/{session_id}")
def get_session(session_id: str) -> dict:
    session = default_store.get(session_id)
    if session is None:
        raise HTTPException(404, f"Session '{session_id}' not found")
    return {"session": session.public()}


@router.get("/{session_id}/recommendations")
def get_recommendations(session_id: str) -> dict:
    """Smart KPI Recommendation Panel — reuses the session's already-connected source to
    surface Executive Metric Hierarchy / ranking / forecast / driver / objective intelligence
    the platform already computes, before the user has typed a prompt. Read-only: never
    mutates the session, never generates a surface. Never fatal — degrades to an
    ``available: false`` panel rather than failing the studio's opening screen."""
    session = default_store.get(session_id)
    if session is None:
        raise HTTPException(404, f"Session '{session_id}' not found")
    from studio_session.recommendations import build_recommendation_panel
    try:
        return build_recommendation_panel(session.config)
    except Exception:
        return _EMPTY_PANEL


@router.post("/{session_id}/reset")
def reset_session(session_id: str) -> dict:
    """Start a fresh conversation on the SAME connected source (Phase 23): clear the
    thread, artifacts, working plan, and edit stacks, but keep the source + its vocabulary
    so the user can begin a new analysis without reconnecting."""
    session = default_store.get(session_id)
    if session is None:
        raise HTTPException(404, f"Session '{session_id}' not found")
    from studio_session.models import WorkingPlan
    session.turns = []
    session.artifacts = []
    session.active_artifact_id = None
    session.working_plan = WorkingPlan()
    session.schemas = {}
    session.overrides = {}
    default_store.persist(session)
    return {"session": session.public()}


@router.post("/{session_id}/message")
def post_message(session_id: str, req: MessageRequest) -> dict:
    session = default_store.get(session_id)
    if session is None:
        raise HTTPException(404, f"Session '{session_id}' not found")
    if not req.text.strip():
        raise HTTPException(422, "Message text is required")
    try:
        turn = apply_message(session, req.text.strip())
    except ConnectorError as exc:
        raise HTTPException(400, str(exc)) from exc
    default_store.persist(session)
    return {
        "turn": turn.model_dump(),
        "artifacts": [a.model_dump() for a in session.artifacts],
        "working_plan": session.working_plan.model_dump(),
    }
