"""
Dashboard intent tests (Phase 22.5, slice 1).

Proves the prompt-aware reading: the spec's executive prompt must surface every theme it
asks for (prompt understanding), a bare prompt falls back to a credible default, and the
output is deterministic + explainable. Pure prompt parsing — no connector needed.
"""
from __future__ import annotations

from dashboard_intelligence import parse_dashboard_intent
from dashboard_intelligence.models import DEFAULT_THEMES, DashboardTheme as T

SPEC_PROMPT = (
    "Create an executive dashboard for sales performance, revenue growth, customer "
    "contribution, product profitability, inventory health, and demand forecasting. "
    "Highlight key business drivers, risks, opportunities, and future projections."
)


def test_spec_prompt_covers_all_requested_themes():
    intent = parse_dashboard_intent(SPEC_PROMPT)
    assert intent.prompt_driven
    for theme in (T.REVENUE, T.GROWTH, T.CUSTOMER, T.PROFITABILITY, T.PRODUCT,
                  T.INVENTORY, T.FORECAST, T.RISK, T.OPPORTUNITY):
        assert intent.wants(theme), f"prompt should request {theme}"
    # Explainability: every theme traces to a trigger token.
    for theme in intent.themes:
        assert theme.value in intent.matched


def test_themes_are_in_canonical_reading_order():
    intent = parse_dashboard_intent(SPEC_PROMPT)
    order = [t.value for t in T]                      # enum declaration order
    idx = [order.index(t.value) for t in intent.themes]
    assert idx == sorted(idx)                         # revenue → … → opportunity


def test_bare_prompt_falls_back_to_default_themes():
    intent = parse_dashboard_intent("")
    assert not intent.prompt_driven
    assert intent.themes == list(DEFAULT_THEMES)


def test_targeted_prompt_selects_only_requested_themes():
    intent = parse_dashboard_intent("inventory health and reorder risk dashboard")
    assert intent.prompt_driven
    assert intent.wants(T.INVENTORY)
    assert intent.wants(T.RISK)
    assert not intent.wants(T.CUSTOMER)
    assert not intent.wants(T.FORECAST)


def test_focus_and_risk_growth_shared_from_intent_engine():
    intent = parse_dashboard_intent("revenue growth dashboard focused on profitability")
    assert intent.risk_growth == "growth"
    assert "profitability" in intent.focus


def test_deterministic():
    a = parse_dashboard_intent(SPEC_PROMPT)
    b = parse_dashboard_intent(SPEC_PROMPT)
    assert a.themes == b.themes and a.matched == b.matched
