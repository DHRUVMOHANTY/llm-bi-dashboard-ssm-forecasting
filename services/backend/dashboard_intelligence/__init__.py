"""
Dashboard Intelligence (Phase 22.5) — the prompt-aware composition brain that sits
between the (correct) semantic runtime and dashboard widget construction.

The semantic runtime decides what is *true*; this layer decides what an executive
dashboard should *show* and in what order, given the prompt. Deterministic and
connector-agnostic: it reasons over SemanticModel / MetricRanking / findings, never
over CSV/SQL specifics.
"""
from __future__ import annotations

from .intent import parse_dashboard_intent
from .models import (
    DEFAULT_THEMES,
    DashboardIntent,
    DashboardTheme,
    PlannedSection,
    SectionPlan,
)
from .filter_planner import ExecutiveFilter, ExecutiveFilterSet, plan_filters
from .quality import (
    DashboardQualityScore,
    missing_supported_themes,
    score_dashboard,
)
from .executive_summary import (
    ExecutiveBriefing,
    InsightCategory,
    build_executive_briefing,
    categorize_finding,
    diversify_insights,
)
from .forecast_confidence import (
    ForecastConfidence,
    build_forecast_confidence,
    forecast_narrative,
    score_forecast_quality,
)
from .section_planner import plan_kpis, plan_sections
from .widget_planner import (
    SectionWidgetPlan,
    WidgetContext,
    WidgetSpec,
    build_context,
    plan_section_widgets,
)

__all__ = [
    "parse_dashboard_intent",
    "DashboardIntent",
    "DashboardTheme",
    "DEFAULT_THEMES",
    "PlannedSection",
    "SectionPlan",
    "plan_kpis",
    "plan_sections",
    "ExecutiveFilter",
    "ExecutiveFilterSet",
    "plan_filters",
    "SectionWidgetPlan",
    "WidgetContext",
    "WidgetSpec",
    "build_context",
    "plan_section_widgets",
    "ForecastConfidence",
    "build_forecast_confidence",
    "forecast_narrative",
    "score_forecast_quality",
    "ExecutiveBriefing",
    "InsightCategory",
    "build_executive_briefing",
    "categorize_finding",
    "diversify_insights",
    "DashboardQualityScore",
    "score_dashboard",
    "missing_supported_themes",
]
