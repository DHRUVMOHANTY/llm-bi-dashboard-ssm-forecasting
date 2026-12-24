"""
Semantic cognition adapter contracts (Phase 20.5, slice 1).

The adapter's job is to make the semantic runtime *speak the language the cognition
layers already understand*. Its output is a :class:`FindingBundle` whose ``findings``
are the very same :class:`~schema_assembler.narrative_planner.Finding` objects the
narrative planner, cognition, and visual-intelligence layers consume today — so there
is exactly ONE findings path, now fed from SemanticModel + query results instead of a
raw CSV frame.

The bundle also records *how* the findings were derived (which measures/dimensions/grain
were explored) for observability and so downstream surfaces can reuse the same QuerySpecs.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from narrative_polarity.models import PolarityAssessment


class ExploredQuery(BaseModel):
    """One QuerySpec the adapter ran while reasoning — kept for reuse + observability."""
    measure: str
    dimension: str | None = None
    time_grain: str | None = None
    purpose: str = ""                 # "trend" | "segment" | "forecastable"


class FindingDTO(BaseModel):
    """Serializable projection of a narrative_planner.Finding (for the API)."""
    kind: str
    column: str
    title: str
    detail: str
    severity: str
    score: float
    magnitude_pct: float | None = None
    value_raw: float | None = None
    signal_type: str | None = None
    entity: str | None = None
    dimension: str | None = None


class FindingBundle(BaseModel):
    """The adapter's result: ranked findings + the reasoning trail."""
    source_name: str
    findings: list[FindingDTO] = Field(default_factory=list)
    archetype: str | None = None      # data-driven story archetype (select_archetype)
    polarity: PolarityAssessment | None = None   # narrative polarity guard (Phase 22 slice 7)
    explored: list[ExploredQuery] = Field(default_factory=list)
    measures_considered: list[str] = Field(default_factory=list)
    dimensions_considered: list[str] = Field(default_factory=list)
    time_dimension: str | None = None
    bundle_version: str = "1.0"
