"""
Phase 27 — Analytical Reasoning Engine.

The Analysis Planner is the deterministic investigation brain that sits between prompt
understanding and artifact generation. Before any chart is drawn, it decides what business
questions matter, what evidence proves them, which findings deserve attention, and which
hypotheses the data supports — so the platform reasons like an analyst, not a dashboard
generator.

It computes no analytics of its own: it reads an existing AnalyticsBundle (Phase 26) and a
SemanticModel (Phase 20) and emits an AnalysisPlan. Slices 3–7 build the evidence engine,
prioritization, recommendations, visual matching, and autonomous mode on this foundation.

Exports:
  AnalysisPlan            — the full investigation plan (S1).
  AnalysisObjective       — the objective + its structured reading (mode, primary theme) (S1).
  BusinessQuestion        — one prioritized, answerability-checked question (S1).
  Hypothesis              — a testable claim scored against the findings (S1).
  EvidenceRequirement     — what must be shown to answer a question (S1; charts in S6).
  InvestigationPath       — an ordered line of inquiry per theme (S1).
  build_analysis_plan     — factory: prompt + bundle + model → AnalysisPlan (S1).
  PlanControls            — explicit AI Studio selections that reweight the plan (S2).
  resolve_emphasis        — PlanControls → emphasized DashboardTheme set (S2).
  controls_from_intent    — CommunicationIntent → PlanControls adapter (S2).
  controls_from_working_plan — studio WorkingPlan → PlanControls adapter (S2).
  PrioritizedInsight      — an ExecutiveInsight with its computed four-factor priority (S4).
  InsightPriority         — the decomposed priority (impact/strategic/confidence/forecast) (S4).
  prioritize_insights     — rank insights by business value, not availability (S4).
  Recommendation          — structured, evidence-backed action (S5).
  build_recommendation    — one Recommendation from insight + forecast + polarity (S5).
  build_recommendations   — rank-ordered recommendations for a list of insights (S5).
  ChartSelection          — the chart that proves a piece of evidence (S6).
  select_chart            — evidence shape → ChartSelection (intent + safe render type) (S6).
  assign_charts           — fill chart_type/chart on a list of EvidenceRequirements (S6).
  ExecutiveBriefing       — the senior-analyst opening narrative (S7).
  build_briefing          — synthesize the briefing from insights + recommendations (S7).
  autonomous_plan         — full senior-analyst review from data alone, no prompt (S7).
"""
from .controls import (
    controls_from_intent,
    controls_from_working_plan,
    resolve_emphasis,
)
from .briefing import build_briefing
from .models import (
    AnalysisObjective,
    AnalysisPlan,
    BusinessQuestion,
    ChartSelection,
    EvidenceRequirement,
    ExecutiveBriefing,
    Hypothesis,
    InvestigationPath,
    PlanControls,
)
from .planner import autonomous_plan, build_analysis_plan
from .prioritization import InsightPriority, PrioritizedInsight, prioritize_insights
from .recommendation import Recommendation, build_recommendation, build_recommendations
from .visual_matching import assign_charts, select_chart

__all__ = [
    "AnalysisPlan",
    "AnalysisObjective",
    "BusinessQuestion",
    "Hypothesis",
    "EvidenceRequirement",
    "ChartSelection",
    "ExecutiveBriefing",
    "InvestigationPath",
    "PlanControls",
    "PrioritizedInsight",
    "InsightPriority",
    "Recommendation",
    "build_analysis_plan",
    "autonomous_plan",
    "build_briefing",
    "prioritize_insights",
    "build_recommendation",
    "build_recommendations",
    "select_chart",
    "assign_charts",
    "resolve_emphasis",
    "controls_from_intent",
    "controls_from_working_plan",
]
