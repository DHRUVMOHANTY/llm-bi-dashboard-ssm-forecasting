"""
Phase 29B.3 — forecast-aware Recommendation Engine.

Evidence-backed, forecast-aware directives for leadership, derived only from drivers, risks,
forecasts and forecast confidence. Never generic advice, never an unsupported action; [] is a
valid answer. Namespaced separately from analysis_planner.recommendation (Phase 27).
"""
from .engine import build_recommendations, recommendations_from_bundle
from .models import Recommendation

__all__ = ["Recommendation", "build_recommendations", "recommendations_from_bundle"]
