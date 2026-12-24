"""
Drill-path contracts (Phase 22, slice 8).

A :class:`DrillPath` is an ordered chain of dimensions a user expands from summary to
detail — Category ▸ Product, Country ▸ Region ▸ City, Year ▸ Quarter ▸ Month. It carries
the parent→child pairs and a confidence so downstream surfaces can offer coherent drills
(Revenue by Category, then drill to Product) instead of unrelated dimension jumps.
Pure data over the SemanticModel + relationship graph; no connector or name hardcoding.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class DrillKind(str, Enum):
    ENTITY = "entity"            # snowflake chain: Category ▸ Product
    GEOGRAPHIC = "geographic"    # Country ▸ Region ▸ City
    TIME = "time"               # Year ▸ Quarter ▸ Month ▸ Day (per date role)


class DrillPath(BaseModel):
    name: str
    kind: DrillKind
    levels: list[str] = Field(default_factory=list)      # coarse → fine (dim names; grains for time)
    entities: list[str] = Field(default_factory=list)    # entity chain (entity drills)
    time_dimension: str | None = None                    # the date role (time drills)
    confidence: float = 1.0

    def pairs(self) -> list[tuple[str, str]]:
        """Consecutive (parent, child) steps."""
        return [(self.levels[i], self.levels[i + 1]) for i in range(len(self.levels) - 1)]

    def child_of(self, level: str) -> str | None:
        """The next finer level below ``level``, if any (what you drill into)."""
        for parent, child in self.pairs():
            if parent == level:
                return child
        return None
