"""
Conversational studio session state (Phase 21, slice 1).

A :class:`StudioSession` is the multi-turn memory of the AI Communication Studio: the
connected source, the *working plan* (the deterministic knobs the conversation has
settled on), the artifacts produced so far, and the turn history. It is the spine the
dialogue manager mutates and the builders read from — the conversation's "document".

Sessions are in-memory only for now (cleared on restart); durable session storage is a
later concern, alongside connection persistence in the governance slice.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from data_connectors.models import ConnectionConfig

# AnalyticsBundle is imported lazily (TYPE_CHECKING only) to avoid circular imports.
# The field is typed Any at runtime; the orchestrator enforces the real type.
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from enterprise_narrative import AnalyticsBundle


class WorkingPlan(BaseModel):
    """The deterministic knobs the conversation has converged on. The single place a
    turn's decisions accumulate — every generation reads from here, so successive turns
    refine rather than reset."""
    surface: str = "dashboard"               # dashboard | presentation | memo
    focus_measures: list[str] = Field(default_factory=list)
    focus_dimensions: list[str] = Field(default_factory=list)
    verbosity: str = "medium"                # minimal | medium | detailed
    theme: str | None = None
    archetype: str | None = None
    time_grain: str = "month"
    # The accumulated natural-language intent — drives the Phase 22.5 dashboard
    # intelligence (themed sections, executive summary, quality) so a dashboard built in
    # the conversation is identical in capability to one from the direct endpoint.
    prompt: str = ""


class StudioArtifact(BaseModel):
    """A surface the studio has generated, addressable in the existing viewers."""
    kind: str                                # dashboard | presentation | memo
    id: str
    route: str
    title: str
    created_turn: int


class StudioTurn(BaseModel):
    index: int
    role: str                                # user | studio
    text: str
    action: str | None = None                # the classified StudioAction.kind (user turns)
    reply: str | None = None                 # studio's natural-language reply (studio turns)
    artifact_id: str | None = None           # artifact produced/affected by this turn


class StudioSession(BaseModel):
    id: str
    source_name: str
    config: ConnectionConfig                 # in-memory only; never serialized to the client
    working_plan: WorkingPlan = Field(default_factory=WorkingPlan)
    artifacts: list[StudioArtifact] = Field(default_factory=list)
    active_artifact_id: str | None = None    # which artifact edits/questions target
    turns: list[StudioTurn] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=datetime.utcnow)   # last activity (for the home)

    # cached askable vocabulary (for the UI + classifier)
    measures: list[str] = Field(default_factory=list)
    ratios: list[str] = Field(default_factory=list)
    dimensions: list[str] = Field(default_factory=list)
    time_dimension: str | None = None
    forecastable: bool = False

    # generated artifact schemas, by id — the pristine base. Never mutated, never sent
    # to the client; edits live in `overrides` and are resolved on top of these.
    schemas: dict[str, Any] = Field(default_factory=dict)
    # per-artifact override stack (list of OverrideOp). The effective artifact = base +
    # replayed overrides; undo pops the last op. Excluded from the client projection.
    overrides: dict[str, list[Any]] = Field(default_factory=dict)
    # Phase 26 S4: single AnalyticsBundle computed once per PACKAGE generation so all
    # three surfaces (dashboard, presentation, memo) share the same archetype, insights,
    # and arc — never independently derived. Excluded from the client projection.
    analytics_bundle: Any | None = Field(default=None, exclude=True)
    # Phase 28: the AnalysisPlan from the same RequestIntelligence as the bundle — shared
    # across surfaces so recommendations / objectives / evidence are identical. Excluded.
    analysis_plan: Any | None = Field(default=None, exclude=True)
    # Phase 39.5: the narrative context (metric / headline / is_stasis) captured during entity
    # injection so the legacy-surface reconciliation can run a FINAL time after the fact gate
    # (which can otherwise re-introduce decline phrasing). Excluded from the client projection.
    reconcile_ctx: Any | None = Field(default=None, exclude=True)
    # Phase 45: the canonical executive thesis (dict), composed during narrative injection and
    # stamped onto every surface AFTER the governance gate so the gate's per-surface text scrubbing
    # can't blank it. Excluded from the client projection (it's re-stamped onto each schema).
    story_thesis: Any | None = Field(default=None, exclude=True)
    # Phase 54H: the ONE read-only Narrative Adapter for this session — built once from the resolved
    # schema, honouring the EKL_NARRATIVE_ADAPTER flag, and shared by every wired consumer so a
    # single Business Context is created once and propagated (never per-surface). Disabled by default
    # → inert → byte-identical runtime. Excluded from the client projection.
    narrative_adapter: Any | None = Field(default=None, exclude=True)
    # Phase 54I: the ONE unified Explainability object for this session — the single source of
    # provenance, built once from the session adapter and referenced by every surface. Inert (and
    # not stamped) when the adapter is unavailable → byte-identical runtime. Excluded.
    explainability: Any | None = Field(default=None, exclude=True)
    # Phase 59A: the ONE CanonicalExecutiveAnalysis for the most recent studio request — the
    # single source of truth from which every surface renderer reads its intelligence. Built once
    # per GENERATE / PACKAGE action and reused by all surfaces in that action so no surface
    # independently re-derives analysis. Excluded from client projection.
    canonical_analysis: Any | None = Field(default=None, exclude=True)

    def current_artifact(self) -> StudioArtifact | None:
        """The active artifact (what edits/questions target) — the explicitly selected
        one if set, else the most recent."""
        if self.active_artifact_id:
            for a in self.artifacts:
                if a.id == self.active_artifact_id:
                    return a
        return self.artifacts[-1] if self.artifacts else None

    def latest_of_kind(self, kind: str) -> StudioArtifact | None:
        for a in reversed(self.artifacts):
            if a.kind == kind:
                return a
        return None

    def add_artifact(self, artifact: StudioArtifact) -> None:
        self.artifacts.append(artifact)
        self.active_artifact_id = artifact.id

    def edit_count(self, artifact_id: str) -> int:
        return len(self.overrides.get(artifact_id, []))

    def public(self) -> dict:
        """Client-safe projection — drops config (secrets), raw base schemas, and the
        analytics bundle (internal narrative state), but surfaces the per-artifact edit
        count so the UI can show an edit-history badge."""
        data = self.model_dump(exclude={"config", "schemas", "overrides", "analytics_bundle"})
        data["edit_counts"] = {aid: len(ops) for aid, ops in self.overrides.items()}
        return data
