"""
Shadow Ranking Validation Sprint — experimental only.

Public API: :func:`compute_shadow_ranking`. NOT imported by any production module (studio_session,
query_dashboard, executive_metric_intelligence, metric_intelligence) — verify with
``grep -rn "shadow_ranking" services/backend --include=*.py`` that only this package and its own
tests/experiment scripts reference it. Production ranking, rendering, and persisted outputs are
untouched by this package's existence.
"""
from __future__ import annotations

from .engine import compute_shadow_ranking
from .models import ShadowCandidateScore, ShadowRankingResult

__all__ = ["compute_shadow_ranking", "ShadowCandidateScore", "ShadowRankingResult"]
