"""
Conversational studio session (Phase 21, slice 1).

The multi-turn spine of the AI Communication Studio: a stateful session over a
connected source, mutated one deterministic turn at a time by the orchestrator. The
LLM is absent here by design — generation routes through the existing builders and the
semantic runtime stays the source of truth.
"""

from .models import StudioArtifact, StudioSession, StudioTurn, WorkingPlan
from .orchestrator import apply_message, create_session
from .store import default_store

__all__ = [
    "StudioSession",
    "StudioTurn",
    "StudioArtifact",
    "WorkingPlan",
    "create_session",
    "apply_message",
    "default_store",
]
