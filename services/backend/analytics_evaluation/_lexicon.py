"""
Phase 70 — shared keyword lexicon.

This evaluation framework audits ALREADY-RENDERED dashboard JSON, most of which predates or lacks
any live Knowledge Pack adapter reference (the source dataset file may no longer even exist — many
are old ``/tmp/pytest-...`` fixtures). So, unlike ``executive_business_reasoning`` (which reuses
live authored ``concept_role``/``polarity`` from the resolved pack), this framework classifies
money-vs-ratio and domain-relevant concepts from TEXT/FORMAT signals already baked into the
schema — a deliberate, bounded approximation, not a re-implementation of the authored ontology.
Every keyword set below is small, closed, and reused by every evaluator that needs it (never
duplicated per-module).
"""
from __future__ import annotations

MONEY_KEYWORDS = (
    "revenue", "cost", "payroll", "spend", "sales", "price", "profit", "cash", "budget",
    "expense", "income", "gmv", "fare", "toll", "amount", "value_usd", " usd", "$",
)

RATIO_KEYWORDS = (
    "rate", "%", "percent", "margin", "ratio", "efficiency", "score", "index", "oee", "churn",
    "retention", "attrition", "conversion", "utilization", "turns", "cycle time", "satisfaction",
    "engagement", "otif", "fill rate", "uptime", "yield", "accuracy", "roas", "cac",
)

# Templated, metric-less headline phrasing this codebase's narrative layer is known to reuse
# verbatim across unrelated domains (found live in the dashboard registry — see
# HEADLINE_QUALITY_REPORT.md) — a generic headline never names a specific business concept.
GENERIC_HEADLINE_PATTERNS = (
    "has plateaued", "is gradually eroding", "the business is standing still",
    "a mixed picture across", "current business structure", "current trajectory suggests",
)

# Step 3 — per-domain expected executive concepts, keyword-matched against headline + executive
# summary + driver/risk/recommendation text. Verbatim from the mission brief.
DOMAIN_EXPECTED_CONCEPTS: dict[str, dict[str, tuple[str, ...]]] = {
    "hr": {
        "retention": ("retention",),
        "attrition": ("attrition", "turnover"),
        "hiring": ("hiring", "recruit", "time to hire", "time_to_hire", "vacancy"),
        "engagement": ("engagement",),
    },
    "crm": {
        "customer_acquisition": ("acquisition",),
        "customer_lifetime_value": ("lifetime value", "clv"),
        "retention": ("retention",),
        "churn": ("churn",),
        "pipeline": ("pipeline",),
    },
    "finance": {
        "margin": ("margin",),
        "cash": ("cash",),
        "profitability": ("profit",),
        "working_capital": ("working capital",),
    },
    "marketing": {
        "roas": ("roas", "return on ad spend"),
        "cac": ("cac", "acquisition cost"),
        "conversion": ("conversion",),
        "campaign_efficiency": ("campaign",),
    },
    "manufacturing": {
        "oee": ("oee",),
        "downtime": ("downtime",),
        "throughput": ("throughput",),
        "quality": ("quality", "defect", "scrap"),
        "inventory": ("inventory", "wip"),
    },
}

# HR-specific: payroll must not dominate unless nothing else is available (Step 3's own callout).
HR_PAYROLL_TOKEN = "payroll"


def _normalize_word_form(s: str) -> str:
    """Collapse ``_``/``-`` to spaces so a raw snake_case/kebab-case column name (``return_on_ad_
    spend``, ``working_capital``) matches a space-separated keyword phrase (``return on ad spend``,
    ``working capital``) — many of this corpus's dashboards render a KPI's literal column name
    verbatim (no humanizing pass ran), so a keyword list authored with spaces would otherwise never
    match it. Single-word keywords (``retention``, ``margin``) already matched either way; this only
    changes behavior for multi-word phrases, which is where the gap was (Evaluator Validation Sprint,
    Step 5)."""
    import re as _re
    return _re.sub(r"[\s_-]+", " ", s or "")


def text_has_any(text: str, keywords: tuple[str, ...]) -> bool:
    low = _normalize_word_form(text).lower()
    return any(_normalize_word_form(k).lower() in low for k in keywords)


def is_money_like(text: str) -> bool:
    return text_has_any(text, MONEY_KEYWORDS) and not text_has_any(text, RATIO_KEYWORDS)


def is_ratio_like(text: str) -> bool:
    return text_has_any(text, RATIO_KEYWORDS)


def is_generic_headline(headline: str) -> bool:
    return text_has_any(headline, GENERIC_HEADLINE_PATTERNS)
