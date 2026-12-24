"""
Synchronous bridge to the flan-t5 transformer for studio refinement (Phase 21, slice 2).

The session orchestrator is synchronous, so this calls the transformer's
``/generate/text`` with a plain sync client and degrades gracefully: any error,
timeout, or downed model returns ``None`` and the caller keeps the deterministic
original. The studio never breaks because the copywriter is unavailable.

Isolated in its own module so tests monkeypatch :func:`generate_prose` directly.
"""

from __future__ import annotations

import logging

import httpx

from config import get_settings

logger = logging.getLogger(__name__)
_TIMEOUT = httpx.Timeout(30.0)


def generate_prose(prompt: str, max_new_tokens: int = 40) -> tuple[str, str] | None:
    """Return (text, model) from the transformer, or None if unavailable/failed."""
    try:
        settings = get_settings()
        with httpx.Client(base_url=settings.transformer_url, timeout=_TIMEOUT) as client:
            resp = client.post("/generate/text", json={
                "task_id": "studio_refine", "prompt": prompt,
                "max_new_tokens": max_new_tokens, "task_type": "refine",
            })
            resp.raise_for_status()
            data = resp.json()
            text = (data.get("text") or "").strip()
            if not text:
                return None
            return text, data.get("model", "transformer")
    except Exception as exc:  # network down, model loading, etc. — non-fatal
        logger.info("studio refine transformer unavailable: %s", exc)
        return None
