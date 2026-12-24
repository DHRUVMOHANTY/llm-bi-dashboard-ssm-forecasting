"""
Unified Workspace API (Phase 25).

GET  /api/workspace/artifacts          — all artifacts across types (dashboard, presentation, memo, session)
POST /api/workspace/cleanup            — purge soft-deleted dashboards + orphaned files
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


def _file_mtime_iso(path: Path) -> str | None:
    """The artifact's own persisted-file mtime, as a universal "last touched" timestamp — a
    dashboard/presentation/memo carries no generation timestamp the workspace list can already
    read consistently (only sessions had one, via `updated_at`), so this gives every artifact
    type the SAME sortable field without needing each generator to stamp one itself."""
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
    except OSError:
        return None


@router.get("/artifacts")
def list_artifacts(
    type: str | None = None,    # dashboard | presentation | memo | session
    search: str | None = None,
) -> dict[str, Any]:
    """Aggregate all non-deleted artifacts across every surface into one flat list.

    Supports optional ``type`` filter and ``search`` (matches title/description).
    Each item has the same shape regardless of artifact kind so the frontend can
    render a generic card grid. Every item's ``meta.updatedAt`` is an ISO timestamp so the
    workspace can sort by Latest/Oldest in addition to A-Z, for every artifact type uniformly."""
    from api.dashboard import _DASH_DIR, _REGISTRY as _dash
    from api.presentations import _PRES_DIR, _REGISTRY as _pres
    from api.memos import _MEMO_DIR, _REGISTRY as _memo
    from studio_session.store import default_store

    items: list[dict[str, Any]] = []

    if type in (None, "dashboard"):
        for s in _dash.values():
            items.append({
                "id": s["dashboardId"], "type": "dashboard",
                "title": s.get("title", "Untitled"),
                "description": s.get("description"),
                "route": f"/dashboard/{s['dashboardId']}",
                "verbosity": s.get("verbosity"),
                "meta": {"widgetCount": len(s.get("widgets", [])),
                        "updatedAt": _file_mtime_iso(_DASH_DIR / f"{s['dashboardId']}.json")},
            })

    if type in (None, "presentation"):
        for s in _pres.values():
            items.append({
                "id": s["presentationId"], "type": "presentation",
                "title": s.get("title", "Untitled Presentation"),
                "description": s.get("subtitle"),
                "route": f"/presentation/{s['presentationId']}",
                "verbosity": s.get("verbosity"),
                "meta": {"slideCount": s.get("slideCount", len(s.get("slides", []))),
                        "updatedAt": _file_mtime_iso(_PRES_DIR / f"{s['presentationId']}.json")},
            })

    if type in (None, "memo"):
        for s in _memo.values():
            items.append({
                "id": s["memoId"], "type": "memo",
                "title": s.get("title", "Untitled Memo"),
                "description": s.get("subtitle"),
                "route": f"/memo/{s['memoId']}",
                "verbosity": None,
                "meta": {"archetype": s.get("archetype"),
                        "updatedAt": _file_mtime_iso(_MEMO_DIR / f"{s['memoId']}.json")},
            })

    if type in (None, "session"):
        for s in default_store.list():
            items.append({
                "id": s.id, "type": "session",
                "title": s.artifacts[-1].title if s.artifacts else s.source_name,
                "description": s.source_name,
                "route": f"/studio/chat/{s.id}",
                "verbosity": None,
                "meta": {
                    "turns": len([t for t in s.turns if t.role == "user"]),
                    "artifacts": len(s.artifacts),
                    "updatedAt": s.updated_at.isoformat(),
                },
            })

    if search:
        q = search.lower()
        items = [
            i for i in items
            if q in i["title"].lower() or q in (i["description"] or "").lower()
        ]

    return {"artifacts": items, "total": len(items)}


@router.post("/cleanup")
def cleanup_artifacts(days: int = 30) -> dict[str, Any]:
    """Remove JSON files in data/ that have no matching registry entry (orphaned files).
    Dashboards now use hard-delete so there are no tombstones to purge."""
    orphaned: list[str] = []

    from api.dashboard import _REGISTRY as _dash, _DASH_DIR
    from api.presentations import _REGISTRY as _pres, _PRES_DIR
    from api.memos import _REGISTRY as _memo, _MEMO_DIR

    for data_dir, registry, id_key in [
        (_DASH_DIR, _dash, "dashboardId"),
        (_PRES_DIR, _pres, "presentationId"),
        (_MEMO_DIR, _memo, "memoId"),
    ]:
        if not data_dir.exists():
            continue
        for path in data_dir.glob("*.json"):
            try:
                import json as _json
                schema = _json.loads(path.read_text(encoding="utf-8"))
                aid = schema.get(id_key)
                if aid and aid not in registry:
                    path.unlink(missing_ok=True)
                    orphaned.append(path.stem)
            except Exception:
                pass

    return {
        "orphaned_removed": orphaned,
        "total_removed": len(orphaned),
    }
