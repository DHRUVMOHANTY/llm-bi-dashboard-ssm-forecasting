"""Session registry for the conversational studio (Phase 21 + Phase 24 S2).

Phase 21: in-memory dict (sessions cleared on restart).
Phase 24 S2: write-through disk persistence. Every session is serialized to
  /data/sessions/{id}.json on create/persist so it survives backend restarts.
  Passwords are stripped before writing (same policy as the frontend savedConnections).
  Schemas and override stacks are excluded from disk (schemas live in /data/dashboards/
  etc.; edits are ephemeral in this revision — Phase 24 S7 will add version history).
  On startup the store re-hydrates from any existing JSON files so in-flight sessions
  resume immediately after a container restart.
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import StudioSession

_SESSIONS_DIR = Path("/data/sessions")


def _strip_password(config: dict[str, Any]) -> dict[str, Any]:
    return {k: (None if k == "password" else v) for k, v in config.items()}


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, StudioSession] = {}
        self._lock = threading.Lock()
        _SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        self._load_from_disk()

    # ── public interface (unchanged from Phase 21) ────────────────────────────

    def create(self, session: StudioSession) -> StudioSession:
        with self._lock:
            self._sessions[session.id] = session
        self._write(session)
        return session

    def get(self, session_id: str) -> StudioSession | None:
        with self._lock:
            sess = self._sessions.get(session_id)
        if sess is not None:
            return sess
        # Cache miss after a restart — try loading from disk.
        return self._read(session_id)

    def list(self) -> list[StudioSession]:
        """All live sessions, most-recently-active first."""
        with self._lock:
            return sorted(self._sessions.values(), key=lambda s: s.updated_at, reverse=True)

    def new_id(self) -> str:
        return f"ses-{uuid.uuid4().hex[:10]}"

    def delete(self, session_id: str) -> None:
        """Remove session from memory and disk. Silent if not found."""
        with self._lock:
            self._sessions.pop(session_id, None)
        self._path(session_id).unlink(missing_ok=True)

    # ── Phase 24 S2: call after every mutation ────────────────────────────────

    def persist(self, session: StudioSession) -> None:
        """Bump updated_at and flush to disk. Call after apply_message / reset."""
        session.updated_at = datetime.utcnow()
        self._write(session)

    # ── disk I/O ──────────────────────────────────────────────────────────────

    def _path(self, session_id: str) -> Path:
        return _SESSIONS_DIR / f"{session_id}.json"

    def _write(self, session: StudioSession) -> None:
        try:
            data = session.model_dump(
                exclude={"schemas", "overrides"},
                mode="json",
            )
            if isinstance(data.get("config"), dict):
                data["config"] = _strip_password(data["config"])
            self._path(session.id).write_text(
                json.dumps(data, ensure_ascii=False, default=str),
                encoding="utf-8",
            )
        except Exception:
            pass  # persistence failure is non-fatal — session still works in-memory

    def _read(self, session_id: str) -> StudioSession | None:
        path = self._path(session_id)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            session = StudioSession.model_validate(data)
            with self._lock:
                self._sessions[session_id] = session
            return session
        except Exception:
            return None

    def _load_from_disk(self) -> None:
        """Re-hydrate sessions from disk at startup (after a container restart)."""
        try:
            for path in sorted(_SESSIONS_DIR.glob("ses-*.json"),
                               key=lambda p: p.stat().st_mtime, reverse=True):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    session = StudioSession.model_validate(data)
                    self._sessions[session.id] = session
                except Exception:
                    pass  # corrupt file — skip silently
        except Exception:
            pass


default_store = SessionStore()
