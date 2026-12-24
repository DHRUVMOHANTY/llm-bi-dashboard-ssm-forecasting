"""
Deterministic dashboard-intent parser (Phase 22.5, slice 1).

Reads a free-text dashboard prompt into a `DashboardIntent` — the ordered set of
analytical THEMES the prompt asked for. Built ON TOP of the existing Phase 19
`intent_engine` so focus chips, risk/growth lean, and archetype detection are shared
(one lexicon, not two); this module adds only the theme mapping a dashboard needs.

No model call, instant, fully unit-testable. Every theme records the token that
triggered it. Connector-agnostic: this inspects the *prompt*, never the data.
"""
from __future__ import annotations

import re

from intent_engine.parser import parse_communication_intent

from .models import DEFAULT_THEMES, DashboardIntent, DashboardTheme

# Theme → trigger keywords (word-START boundary match, mirroring intent_engine). Order is
# the canonical reading order. Keywords are business vocabulary, never table/column names.
_THEME_LEXICON: list[tuple[DashboardTheme, list[str]]] = [
    (DashboardTheme.REVENUE, ["revenue", "sales", "top-line", "top line", "turnover",
                              "bookings", "gmv", "billings", "income"]),
    (DashboardTheme.GROWTH, ["growth", "grow", "expansion", "expand", "momentum", "trend",
                             "trending", "increase", "trajectory", "accelerat", "yoy",
                             "year-over-year", "year over year", "scale", "scaling"]),
    (DashboardTheme.PROFITABILITY, ["profitability", "profit", "margin", "cogs", "cost of goods",
                                    "gross", "net income", "bottom-line", "bottom line",
                                    "contribution margin", "ebitda", "markup", "cost"]),
    (DashboardTheme.CUSTOMER, ["customer", "client", "account", "segment", "cohort", "retention",
                               "churn", "acquisition", "contribution", "ltv", "loyalty", "buyer"]),
    (DashboardTheme.PRODUCT, ["product", "sku", "catalog", "catalogue", "item", "category",
                              "categories", "merchandis", "assortment", "portfolio"]),
    (DashboardTheme.INVENTORY, ["inventory", "stock", "reorder", "re-order", "warehouse",
                                "fulfil", "fulfill", "on hand", "on-hand", "units in stock",
                                "stockout", "stock-out", "replenish", "supply"]),
    (DashboardTheme.FORECAST, ["forecast", "forecasting", "projection", "project", "predict",
                               "prediction", "outlook", "future", "demand", "pipeline",
                               "what-if", "trajectory", "ssm", "next quarter", "next year"]),
    (DashboardTheme.RISK, ["risk", "threat", "decline", "declining", "concern", "exposure",
                           "anomaly", "anomalies", "warning", "alert", "downturn", "crisis",
                           "underperform", "weakness", "issue"]),
    (DashboardTheme.OPPORTUNITY, ["opportunity", "opportunit", "upside", "untapped", "potential",
                                  "whitespace", "white space", "driver", "drivers", "lever",
                                  "best-perform", "top-perform", "winner"]),
]


def _kw_match(text: str, kw: str) -> bool:
    """Word-start boundary match (same semantics as intent_engine._kw_match)."""
    return re.search(r"\b" + re.escape(kw), text) is not None


def parse_dashboard_intent(prompt: str | None) -> DashboardIntent:
    """Deterministically read a dashboard prompt into its requested analytical themes.

    A prompt that signals no theme falls back to a credible executive default
    (`DEFAULT_THEMES`); the section planner still prunes both to model support."""
    raw = (prompt or "").strip()
    text = raw.lower()

    # Reuse the shared lexicon parser for focus chips / risk-growth / archetype.
    comm = parse_communication_intent(raw)

    themes: list[DashboardTheme] = []
    matched: dict[str, str] = {}
    for theme, keywords in _THEME_LEXICON:
        for kw in keywords:
            if _kw_match(text, kw):
                themes.append(theme)
                matched[theme.value] = kw
                break

    prompt_driven = bool(themes)
    # Confidence: the share of the theme vocabulary the prompt explicitly signalled.
    confidence = round(len(matched) / len(_THEME_LEXICON), 2)
    if not themes:
        themes = list(DEFAULT_THEMES)

    return DashboardIntent(
        themes=themes,
        focus=comm.focus,
        risk_growth=comm.risk_growth,
        archetype=comm.archetype,
        prompt_driven=prompt_driven,
        confidence=confidence,
        matched=matched,
        raw_prompt=raw,
    )
