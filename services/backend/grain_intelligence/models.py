"""
Grain intelligence contracts (Phase 22, slice 4).

Where Slice 2 ranks *measures*, this layer reasons about *entities*: which fact is the
analytical centre of the model and what business grain it represents. The
:class:`GrainProfile` carries the chosen primary fact, an inferred business grain label
("Order Line", "Transaction"), the per-candidate scores, and a human-readable selection
reason — the explainability the spec asks for.

Pure data over SemanticModel / RelationshipGraph signals. No connector specifics.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class FactScore(BaseModel):
    """One fact candidate's scored signals (explainability + debugging)."""
    entity: str
    table: str
    grain_label: str
    score: float                         # 0–1 combined
    centrality: float = 0.0              # relationship connectivity + reachability
    measure_density: float = 0.0         # normalized measure count
    metric_importance: float = 0.0       # normalized strategic-measure weight
    time_reachable: float = 0.0          # 1 own spine · 0.7 reachable · 0 none
    row_signal: float = 0.0              # normalized row count — tiebreak only
    is_primary: bool = False


class GrainProfile(BaseModel):
    """The model's analytical centre — primary fact + business grain + why."""
    primary_fact: str | None = None      # entity name
    table: str | None = None
    grain_label: str | None = None
    centrality_score: float = 0.0
    selection_reason: str = ""
    candidates: list[FactScore] = Field(default_factory=list)
