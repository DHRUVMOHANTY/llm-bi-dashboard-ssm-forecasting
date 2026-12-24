"""
Phase 36.5 — Executive Relevance Engine.

Governs WHAT reaches the executive. The platform already knows what's correct; this layer
decides what's worth their attention — suppressing technical and vanity metrics, duplicate
charts, filler slides, and anything that doesn't support the narrative. Judgment, not
analytics: it ranks and prunes existing outputs, it computes nothing new.

  relevance_engine — RelevanceScore + score_kpi / score_slide (consumes metric intelligence)
  kpi_filter       — suppress technical/vanity KPIs, cap executive cards
  filler_detector  — transition/motivational/dataless slides
  chart_dedupe     — same metric + same conclusion → keep the best
  slide_budget     — hard deck caps, protecting hero/decision/forecast
  curate           — orchestrate + CurationReport (signalDensity, removed*)
"""
from __future__ import annotations

from .relevance_engine import (
    RelevanceScore, score_kpi, score_slide, is_technical, is_vanity_count,
)
from .kpi_filter import filter_dashboard_kpis, KpiFilterResult, KpiDecision
from .filler_detector import is_filler, filler_subtitle
from .chart_dedupe import dedupe_charts
from .slide_budget import enforce_budget, BUDGETS
from .curate import curate_package, CurationReport

__all__ = [
    "RelevanceScore", "score_kpi", "score_slide", "is_technical", "is_vanity_count",
    "filter_dashboard_kpis", "KpiFilterResult", "KpiDecision",
    "is_filler", "filler_subtitle", "dedupe_charts", "enforce_budget", "BUDGETS",
    "curate_package", "CurationReport",
]
