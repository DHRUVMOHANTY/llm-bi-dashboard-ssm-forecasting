"""
v1.2 Task 2/7 — Domain-aware recommendation language.

Found live: ``_decision_from()`` hardcoded ``option_a="Build a new growth engine"`` for EVERY
``strategic_stagnation`` verdict, regardless of detected domain — confirmed on a real HR dataset
("Workforce Health And Capability Has Plateaued" → "Recommended: Build a new growth engine.").
"Growth engine" is SaaS/startup jargon; it means nothing concrete for HR, Supply Chain,
Manufacturing, or any non-revenue domain, and the mission names this exact phrase as forbidden
for HR.

This module never changes the DECISION (still "act", still archetype-gated) — only the wording,
picked deterministically from the domain the Narrative Adapter already resolved (no LLM, no new
architecture) and, where possible, from the specific metric driving the verdict.
"""
from __future__ import annotations

# domain → [(keyword-in-metric-name, phrase), ...], most specific first. Falls through to the
# domain default when no keyword matches, then to a fully generic (but still concrete, non-jargon)
# phrase when the domain itself isn't recognised.
_DOMAIN_INITIATIVES: dict[str, tuple[tuple[str, str], ...]] = {
    "hr": (
        ("payroll", "Conduct a Compensation Review"),
        ("attrition", "Launch a Retention Program"),
        ("retention", "Launch a Retention Program"),
        ("vacan", "Launch a Recruitment Strategy"),
        ("hir", "Launch a Recruitment Strategy"),
        ("train", "Launch a Training Initiative"),
        ("engag", "Launch an Employee Engagement Program"),
        ("productiv", "Launch a Productivity Improvement Program"),
    ),
    "finance": (
        ("margin", "Identify a New Margin Improvement Lever"),
        ("cash", "Launch a Working Capital Initiative"),
        ("revenue", "Pursue a New Revenue Initiative"),
        ("cost", "Launch a Cost Reduction Program"),
    ),
    "marketing": (
        ("cac", "Improve Customer Acquisition Efficiency"),
        ("roas", "Reallocate Spend to Higher-ROAS Channels"),
        ("conversion", "Launch a Conversion Optimisation Initiative"),
        ("campaign", "Launch a New Campaign Strategy"),
    ),
    "supply_chain": (
        ("otif", "Launch an On-Time-In-Full Improvement Program"),
        ("inventory", "Launch an Inventory Optimisation Initiative"),
        ("forecast", "Improve Forecast Accuracy"),
    ),
    "logistics": (
        ("otif", "Launch an On-Time-In-Full Improvement Program"),
        ("delivery", "Launch a Delivery Performance Initiative"),
        ("freight", "Launch a Freight Cost Reduction Initiative"),
    ),
    "manufacturing": (
        ("oee", "Launch an OEE Improvement Program"),
        ("downtime", "Launch a Downtime Reduction Program"),
        ("yield", "Launch a Yield Improvement Initiative"),
        ("quality", "Launch a Quality Improvement Initiative"),
        ("scrap", "Launch a Scrap Reduction Initiative"),
    ),
    "crm": (
        ("churn", "Launch a Customer Retention Initiative"),
        ("clv", "Launch a Customer Lifetime Value Initiative"),
        ("ltv", "Launch a Customer Lifetime Value Initiative"),
        ("retention", "Launch a Customer Retention Initiative"),
    ),
    "saas": (
        ("churn", "Launch a Retention and Expansion Initiative"),
        ("expansion", "Launch an Expansion Initiative"),
        ("mrr", "Launch a Recurring Revenue Growth Initiative"),
        ("arr", "Launch a Recurring Revenue Growth Initiative"),
    ),
    "retail": (
        ("inventory", "Launch an Inventory Optimisation Initiative"),
        ("sales", "Launch a Merchandising Initiative"),
    ),
}

_DOMAIN_DEFAULT: dict[str, str] = {
    "hr": "Launch a Hiring and Retention Initiative",
    "finance": "Identify a New Revenue or Margin Lever",
    "marketing": "Launch a New Campaign Strategy",
    "supply_chain": "Launch a Supply Chain Resilience Initiative",
    "logistics": "Launch a Network Efficiency Initiative",
    "manufacturing": "Launch a Production Improvement Program",
    "crm": "Launch a Customer Retention Initiative",
    "saas": "Launch an Expansion and Retention Initiative",
    "retail": "Launch a Merchandising Initiative",
}

# hpcl_* / esg_hse / procurement / asset_mgmt / aviation / lpg / pipeline / refinery / terminal
# packs don't have a dedicated example in the mission text; alias them to the nearest recognised
# domain rather than leaving them on the generic fallback.
_DOMAIN_ALIAS: dict[str, str] = {
    "hpcl_finance": "finance", "hpcl_procurement": "finance", "hpcl_supply_chain": "supply_chain",
    "hpcl_asset_mgmt": "manufacturing", "hpcl_retail": "retail",
}


def domain_from_adapter(adapter) -> str | None:
    """The bare business-unit domain key (``"hr"``, not ``"generic/hr"``), or ``None`` when the
    adapter is absent/disabled — the same ``.to_dict()`` access pattern established in v1.1/67A."""
    domain_fn = getattr(adapter, "business_domain", None) if adapter is not None else None
    domain = domain_fn() if callable(domain_fn) else None
    if domain is None:
        return None
    pack_key = domain.to_dict().get("lineage", {}).get("knowledgePack", "")
    if "/" not in pack_key:
        return None
    _org, bu = pack_key.split("/", 1)
    bu = bu.strip().lower()
    return _DOMAIN_ALIAS.get(bu, bu)


def stagnation_initiative(domain: str | None, metric: str | None) -> str:
    """The domain-appropriate replacement for the old hardcoded "Build a new growth engine"."""
    if domain and domain in _DOMAIN_INITIATIVES:
        low_metric = (metric or "").lower()
        for keyword, phrase in _DOMAIN_INITIATIVES[domain]:
            if keyword in low_metric:
                return phrase
        return _DOMAIN_DEFAULT[domain]
    if metric:
        return f"Launch a Targeted Improvement Initiative for {metric}"
    return "Launch a Targeted Improvement Initiative"
