"""
Studio artifact persistence helpers (Phase 59A extraction).

These helpers were previously embedded in api.studio / api.generate and could
only be imported from those modules — which triggered the full FastAPI + database
import chain (asyncpg etc.) even in test environments.

Moved here so orchestrator.py can import them without FastAPI dependencies.
The API modules re-import from here to keep a single implementation.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_BACKEND_ROOT = Path(__file__).parent.parent
_DASHBOARD_DIR = _BACKEND_ROOT / "data" / "dashboards"
_MEMO_DIR = _BACKEND_ROOT / "data" / "memos"
_PRESENTATION_DIR = _BACKEND_ROOT / "data" / "presentations"


def persist_and_register_memo(schema: dict[str, Any]) -> None:
    """Write memo JSON to disk and hot-register for immediate GET access."""
    try:
        _MEMO_DIR.mkdir(parents=True, exist_ok=True)
        (_MEMO_DIR / f"{schema['memoId']}.json").write_text(
            json.dumps(schema, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        logger.warning("Memo persistence failed (non-fatal): %s", exc)
    try:
        from api.memos import _REGISTRY as _MEMO_REGISTRY  # noqa: PLC0415
        _MEMO_REGISTRY[schema["memoId"]] = schema
    except Exception as exc:
        logger.warning("Memo registry update failed (non-fatal): %s", exc)


def persist_and_register_presentation(schema: dict[str, Any]) -> None:
    """Write presentation JSON to disk and hot-register for immediate GET access."""
    try:
        _PRESENTATION_DIR.mkdir(parents=True, exist_ok=True)
        path = _PRESENTATION_DIR / f"{schema['presentationId']}.json"
        path.write_text(json.dumps(schema, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.info("Presentation persisted: %s", path)
    except Exception as exc:
        logger.warning("Presentation persistence failed (non-fatal): %s", exc)
    try:
        from api.presentations import _REGISTRY as _PRES_REGISTRY  # noqa: PLC0415
        _PRES_REGISTRY[schema["presentationId"]] = schema
    except Exception as exc:
        logger.warning("Presentation registry update failed (non-fatal): %s", exc)
