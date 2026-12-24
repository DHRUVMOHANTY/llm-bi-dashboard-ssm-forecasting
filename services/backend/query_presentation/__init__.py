"""
Query-driven presentation generation (Phase 20.5, slice 4).

Builds the existing PresentationSchema from the semantic runtime by feeding the mature
narrative engine a synthesized (df, SemanticMetadata) — metric-aware, reusing findings,
archetype, slide planning, and visual intent unchanged.
"""

from .builder import build_query_presentation, build_query_presentation_with_forecast

__all__ = ["build_query_presentation", "build_query_presentation_with_forecast"]
