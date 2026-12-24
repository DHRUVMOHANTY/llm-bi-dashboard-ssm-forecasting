"""Contracts for the semantic studio (Phase 20.5, slice 5)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SemanticFocus(BaseModel):
    """What the prompt asked to talk about, resolved to model nodes."""
    measures: list[str] = Field(default_factory=list)
    dimensions: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    time_grain: str | None = None
    matched: dict[str, str] = Field(default_factory=dict)   # prompt term → model node


class SemanticEntities(BaseModel):
    """The askable vocabulary of a connected source (for the studio's prompt UI)."""
    source_name: str
    entities: list[str] = Field(default_factory=list)
    measures: list[str] = Field(default_factory=list)
    ratios: list[str] = Field(default_factory=list)         # non-additive measures
    dimensions: list[str] = Field(default_factory=list)
    time_dimension: str | None = None
    forecastable: bool = False
