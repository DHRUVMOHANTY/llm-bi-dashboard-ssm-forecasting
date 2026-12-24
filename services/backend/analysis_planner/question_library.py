"""
Phase 27 S1/S3 — the question library: the planner's analytical knowledge.

A senior analyst doesn't invent questions from nothing; they apply a repertoire of
standard lines of inquiry per business theme, and each question is answered not by a single
chart but by a *set* of complementary evidence. This module encodes both:

  - one ordered set of `QuestionTemplate`s per `DashboardTheme` (S1)
  - per-question `supporting` evidence specs that, with the question's own primary evidence,
    form the full evidence set an analyst would assemble (S3)

Example — "Is customer growth slowing?" is answered by:
  primary:    customer-count trend over time
  supporting: regional contribution, acquisition concentration, forecast trend

Each template/spec is business vocabulary only — never a table or column. The planner binds
them to concrete measures/dimensions from the SemanticModel at plan time, and drops any
piece of evidence the model can't actually supply. Connector-agnostic by construction.
"""
from __future__ import annotations

from dataclasses import dataclass

from dashboard_intelligence.models import DashboardTheme


# Capability a piece of evidence needs, checked against the model by the planner:
#   measure        — any strategic measure exists
#   measure+time   — a strategic measure AND a time spine
#   measure+dim    — a strategic measure AND a sliceable (categorical/geo) dimension
#   measure+geo    — a strategic measure AND a geographic dimension
#   count+time     — a COUNT measure (customers/products/orders) AND a time spine
#   count+dim      — a COUNT measure AND a sliceable dimension
#   forecastable   — a time spine exists (forecast target)
NEEDS = (
    "measure", "measure+time", "measure+dim", "measure+geo",
    "count+time", "count+dim", "forecastable",
)


@dataclass(frozen=True)
class EvidenceSpec:
    """One piece of supporting evidence: its analytical shape, what it needs, and a label."""
    evidence_kind: str           # one of analysis_planner.models.EVIDENCE_KINDS
    needs: str                   # one of NEEDS — checked for answerability independently
    label: str                   # human fragment, e.g. "regional contribution"


@dataclass(frozen=True)
class QuestionTemplate:
    key: str                     # stable id suffix, unique within a theme
    theme: DashboardTheme
    text: str
    evidence_kind: str           # the PRIMARY evidence shape that answers it
    needs: str                   # the primary evidence's capability requirement
    base_priority: float         # 0–100 executive weight
    hypothesis: str              # the default claim this question tests
    direction: str = "neutral"   # positive | negative | neutral — the hypothesis's claimed lean
    supporting: tuple[EvidenceSpec, ...] = ()   # extra evidence completing the answer (S3)


# Shorthand for building supporting specs compactly.
def _e(kind: str, needs: str, label: str) -> EvidenceSpec:
    return EvidenceSpec(kind, needs, label)


# ── The repertoire ────────────────────────────────────────────────────────────
# Ordered within a theme as an analyst would sequence them: establish the top-line
# movement, decompose by segment, test concentration, then project forward. Diagnostic
# "lead" questions carry the richest supporting evidence; single-shape questions carry none.

_LIBRARY: dict[DashboardTheme, list[QuestionTemplate]] = {
    DashboardTheme.REVENUE: [
        QuestionTemplate("trend", DashboardTheme.REVENUE,
            "How is total revenue trending over the period?",
            "trend", "measure+time", 90,
            "Revenue is growing period-over-period.", "positive",
            supporting=(_e("contribution", "measure+dim", "revenue by segment"),
                        _e("forecast", "forecastable", "revenue outlook"))),
        QuestionTemplate("by_segment", DashboardTheme.REVENUE,
            "Which segments contribute most to revenue?",
            "contribution", "measure+dim", 80,
            "Revenue is broadly distributed across segments.", "neutral",
            supporting=(_e("concentration", "measure+dim", "top-contributor concentration"),)),
        QuestionTemplate("concentration", DashboardTheme.REVENUE,
            "How concentrated is revenue across the top contributors?",
            "concentration", "measure+dim", 70,
            "Revenue is concentrated in a small number of contributors.", "negative"),
    ],
    DashboardTheme.GROWTH: [
        QuestionTemplate("accel", DashboardTheme.GROWTH,
            "Is growth accelerating or decelerating?",
            "trend", "measure+time", 92,
            "Growth momentum is accelerating.", "positive",
            supporting=(_e("contribution", "measure+dim", "growth by segment"),
                        _e("forecast", "forecastable", "growth outlook"))),
        QuestionTemplate("drivers", DashboardTheme.GROWTH,
            "Which segments are driving or dragging growth?",
            "contribution", "measure+dim", 82,
            "Growth is led by a few high-performing segments.", "neutral",
            supporting=(_e("comparison", "measure+dim", "ranked segment performance"),)),
        QuestionTemplate("breadth", DashboardTheme.GROWTH,
            "Is growth broad-based or narrowly concentrated?",
            "concentration", "measure+dim", 68,
            "Growth is narrowly concentrated and therefore fragile.", "negative"),
    ],
    DashboardTheme.PROFITABILITY: [
        QuestionTemplate("margin_trend", DashboardTheme.PROFITABILITY,
            "How is profitability trending over the period?",
            "trend", "measure+time", 88,
            "Margins are holding or improving.", "positive",
            supporting=(_e("comparison", "measure+dim", "margin by segment"),)),
        QuestionTemplate("margin_by_segment", DashboardTheme.PROFITABILITY,
            "Which segments are most and least profitable?",
            "comparison", "measure+dim", 78,
            "Profitability varies materially across segments.", "neutral"),
    ],
    DashboardTheme.CUSTOMER: [
        QuestionTemplate("growth", DashboardTheme.CUSTOMER,
            "Is customer growth slowing?",
            "trend", "count+time", 84,
            "Customer growth is slowing.", "negative",
            supporting=(_e("contribution", "measure+geo", "regional contribution"),
                        _e("concentration", "measure+dim", "acquisition concentration"),
                        _e("forecast", "forecastable", "forecast trend"))),
        QuestionTemplate("concentration", DashboardTheme.CUSTOMER,
            "How concentrated is revenue across customers?",
            "concentration", "measure+dim", 76,
            "Revenue depends on a small set of key accounts.", "negative"),
        QuestionTemplate("by_region", DashboardTheme.CUSTOMER,
            "Which regions contribute most to customer value?",
            "contribution", "measure+geo", 66,
            "Customer value is geographically concentrated.", "neutral"),
    ],
    DashboardTheme.PRODUCT: [
        QuestionTemplate("mix", DashboardTheme.PRODUCT,
            "Which products or categories drive performance?",
            "contribution", "measure+dim", 80,
            "A few products drive the majority of performance.", "neutral",
            supporting=(_e("concentration", "measure+dim", "catalog concentration"),)),
        QuestionTemplate("concentration", DashboardTheme.PRODUCT,
            "How concentrated is performance across the catalog?",
            "concentration", "measure+dim", 70,
            "Performance is concentrated in a narrow product set.", "negative"),
        QuestionTemplate("ranking", DashboardTheme.PRODUCT,
            "Which products are top and bottom performers?",
            "comparison", "measure+dim", 64,
            "Top and bottom performers differ sharply.", "neutral"),
    ],
    DashboardTheme.INVENTORY: [
        QuestionTemplate("levels", DashboardTheme.INVENTORY,
            "How are inventory levels trending?",
            "trend", "measure+time", 72,
            "Inventory levels are stable.", "neutral",
            supporting=(_e("concentration", "measure+dim", "inventory concentration by product"),)),
        QuestionTemplate("by_product", DashboardTheme.INVENTORY,
            "Where is inventory concentrated or at risk?",
            "concentration", "measure+dim", 64,
            "Inventory is concentrated in a few SKUs.", "negative"),
    ],
    DashboardTheme.FORECAST: [
        QuestionTemplate("outlook", DashboardTheme.FORECAST,
            "What does the forecast project for the headline metric?",
            "forecast", "forecastable", 86,
            "The forecast projects continued growth.", "positive",
            supporting=(_e("trend", "measure+time", "historical trend context"),)),
        QuestionTemplate("deteriorating", DashboardTheme.FORECAST,
            "Is the forecast trajectory deteriorating?",
            "forecast", "forecastable", 74,
            "The forecast trajectory is deteriorating.", "negative"),
    ],
    DashboardTheme.RISK: [
        QuestionTemplate("declines", DashboardTheme.RISK,
            "Which metrics are declining fastest?",
            "variance", "measure+time", 88,
            "One or more strategic metrics are in material decline.", "negative",
            supporting=(_e("trend", "measure+time", "decline trend"),
                        _e("comparison", "measure+dim", "worst-performing segments"))),
        QuestionTemplate("anomaly", DashboardTheme.RISK,
            "Are there anomalies or outliers in recent performance?",
            "variance", "measure+dim", 72,
            "Recent performance contains material anomalies.", "negative"),
        QuestionTemplate("forecast_risk", DashboardTheme.RISK,
            "Does the forecast signal downside risk?",
            "forecast", "forecastable", 70,
            "The forecast signals downside risk.", "negative"),
    ],
    DashboardTheme.OPPORTUNITY: [
        QuestionTemplate("upside", DashboardTheme.OPPORTUNITY,
            "Where are the strongest growth opportunities?",
            "comparison", "measure+dim", 86,
            "Specific segments show outsized upside.", "positive",
            supporting=(_e("contribution", "measure+dim", "contribution by segment"),)),
        QuestionTemplate("untapped", DashboardTheme.OPPORTUNITY,
            "Which underpenetrated segments have headroom?",
            "contribution", "measure+dim", 72,
            "Underpenetrated segments have material headroom.", "positive"),
        QuestionTemplate("leaders", DashboardTheme.OPPORTUNITY,
            "Which performers should we double down on?",
            "comparison", "measure+dim", 66,
            "A small set of leaders merits reinforced investment.", "positive"),
    ],
}


def templates_for(theme: DashboardTheme) -> list[QuestionTemplate]:
    """All question templates for a theme, in canonical analytical order."""
    return list(_LIBRARY.get(theme, []))


def all_templates() -> list[QuestionTemplate]:
    """Every template across every theme (for tests / coverage)."""
    return [t for ts in _LIBRARY.values() for t in ts]
