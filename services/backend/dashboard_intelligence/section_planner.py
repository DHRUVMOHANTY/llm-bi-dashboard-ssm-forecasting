"""
Section planner + KPI hierarchy (Phase 22.5, slice 2).

Two deterministic decisions an executive dashboard must get right, both grounded in the
semantic runtime (never in column/table names):

1. **Which sections to show, in what order.** Each requested theme is scored
   ``section_score = intent_priority × model_support``:
     - *intent_priority* = the section's executive weight × whether the prompt explicitly
       asked for it (vs a default fill);
     - *model_support* (0–1) = can the model actually answer this theme? (profitability
       needs a profit/margin measure; inventory needs a stock-level measure; forecast
       needs an additive measure on a time spine; …).
   A theme with zero support is recorded but not rendered — that gap drives prompt
   coverage (foundation for the slice-8 quality score). Support is decided from metric
   ROLES + relationship reachability, so it generalises across every connector.

2. **What leads the KPI row.** Ordering comes from Metric Intelligence
   (:mod:`metric_intelligence`). A strategic metric (Revenue/Profit/Margin — tiers 1–2)
   may NEVER be outranked by an operational one (Unit Price/Quantity/Freight). When any
   strategic metric exists, the row is revenue-first by construction (Revenue carries the
   highest importance via dependency-centrality — Profit and Margin derive from it).
"""
from __future__ import annotations

import re

from metric_engine.models import MetricCatalog
from metric_intelligence.models import MetricRanking, MetricRole
from semantic_model.models import SemanticModel

from .intent import _THEME_LEXICON, _kw_match
from .models import DashboardIntent, DashboardTheme, PlannedSection, SectionPlan

# Theme → (section id, title, description, executive weight). Several themes can map to one
# section (risk + opportunity share "Risks & Opportunities"); they merge, keeping max score.
_THEME_SECTION: dict[DashboardTheme, tuple[str, str, str, float]] = {
    DashboardTheme.REVENUE:      ("kpi_overview", "KPI Overview", "Strategic top-line metrics", 1.00),
    DashboardTheme.GROWTH:       ("growth_analysis", "Growth Analysis", "Trend and momentum over time", 0.90),
    DashboardTheme.FORECAST:     ("forecast_outlook", "Forecast & Outlook", "Demand projection and confidence", 0.85),
    DashboardTheme.PROFITABILITY:("profitability", "Product Profitability", "Profit, margin, and contribution", 0.88),
    DashboardTheme.CUSTOMER:     ("customer_analysis", "Customer Analysis", "Contribution and segments", 0.82),
    DashboardTheme.PRODUCT:      ("product_analysis", "Product Analysis", "Performance by product", 0.80),
    DashboardTheme.INVENTORY:    ("inventory_health", "Inventory Health", "Stock levels and reorder risk", 0.70),
    DashboardTheme.RISK:         ("risks_opportunities", "Risks & Opportunities", "Key drivers, risks, and upside", 0.78),
    DashboardTheme.OPPORTUNITY:  ("risks_opportunities", "Risks & Opportunities", "Key drivers, risks, and upside", 0.78),
}

# Canonical executive reading order for rendered sections (executive_summary is added by
# slice 6; here we order the theme-driven sections).
_SECTION_ORDER = [
    "kpi_overview", "growth_analysis", "customer_analysis", "product_analysis",
    "profitability", "inventory_health", "forecast_outlook", "risks_opportunities",
]

# Negative-leaning severities → a risk section is strongly supported.
_NEGATIVE_SEVERITY = {"warning", "critical", "negative", "high", "danger"}


# ── KPI hierarchy ─────────────────────────────────────────────────────────────────

# Roles allowed in the default executive KPI row: strategic currency, ratios (Margin),
# and business counts. Operational volume is fill-only; per-unit / raw-ratio never appear.
_KPI_DEFAULT_ROLES = {
    MetricRole.DERIVED_STRATEGIC, MetricRole.CURRENCY_ADDITIVE,
    MetricRole.RATIO, MetricRole.COUNT,
}
_STRATEGIC_TIERS = {1, 2}   # tier 1 = Revenue/Profit, tier 2 = Margin/Count
_MIN_STRATEGIC_KPIS = 4     # below this, admit operational volume to fill out a thin KPI row


def _is_per_unit_avg(name: str) -> bool:
    """A per-unit average (Average Value per Unit / Avg Price per Unit) — operational, not
    executive. Distinct from Margin %, which does not mention 'per unit'."""
    n = (name or "").lower()
    return "per unit" in n and any(w in n for w in ("average", "avg", "value", "price"))


def _is_structural_or_technical(name: str) -> bool:
    """v1.2 Task 6 — Record Count/Row Count/primary keys/IDs/data-quality metrics must never
    appear on an executive dashboard. Reuses Phase 67A's own name-pattern classification
    (checked before any EKL lookup, so it needs no adapter/profile here)."""
    try:
        from executive_metric_intelligence import MetricClass, classify_metric
    except Exception:                                                    # pragma: no cover
        return False
    return classify_metric(name).metric_class in (MetricClass.STRUCTURAL, MetricClass.TECHNICAL)


def plan_kpis(
    model: SemanticModel, catalog: MetricCatalog, ranking: MetricRanking,
    intent: DashboardIntent, limit: int,
) -> list[str]:
    """The executive KPI row, strategic-first, via Metric Intelligence.

    Guarantees (slice-2 contract):
      • whenever a strategic metric exists it leads the row (revenue-first);
      • no operational metric (per-unit/volume) outranks a strategic one;
      • per-unit and raw-ratio measures are excluded from the default row (they were the
        noise — "Unit Price", "Average Value per Unit" — that buried Revenue).
    Inventory levels are admitted only when the prompt asks for inventory."""
    profiles = {p.name: p for p in ranking.profiles}
    # Never-eligible roles: per-unit rates, raw stored ratios, other. Inventory only when asked.
    excluded = {MetricRole.PER_UNIT, MetricRole.RATIO_RAW, MetricRole.OTHER}
    if not intent.wants(DashboardTheme.INVENTORY):
        excluded.add(MetricRole.INVENTORY_LEVEL)

    def _eligible(p) -> bool:
        if p.role in excluded or _is_per_unit_avg(p.name):
            return False
        # Phase 42: a currency/volume measure demoted to tier-4 is a catalog/per-unit attribute
        # (Product Cost on the Products dimension) — never an executive KPI.
        if p.tier >= 4 and p.role in (MetricRole.CURRENCY_ADDITIVE, MetricRole.OPERATIONAL_VOLUME):
            return False
        # Phase 42: a demoted vanity entity count (Supplier/Circuit/Language Count → tier-3) must
        # not pad the executive row — keep it out entirely (a shorter, strategic row beats filler).
        if p.role is MetricRole.COUNT and p.tier >= 3:
            return False
        # v1.2 Task 6 — Structural/Technical suppression: Record Count/Row Count/primary keys/IDs
        # and data-quality metrics must never reach the executive KPI row (name-pattern check only,
        # no adapter needed — see executive_metric_intelligence.classify_metric Ruleset 1).
        if _is_structural_or_technical(p.name):
            return False
        return True

    eligible = [p.name for p in ranking.profiles if _eligible(p)]
    # Strategic tiers (1–2) lead — this now INCLUDES Phase-42-promoted executive volume
    # (Revenue/GMV/Points/Wins) and core business counts, and EXCLUDES demoted vanity counts
    # (Circuit/Language/Supplier Count → tier 3). Everything else is fill. Order by importance.
    primary = [n for n in eligible if profiles[n].tier in _STRATEGIC_TIERS]
    fill = [n for n in eligible if profiles[n].tier not in _STRATEGIC_TIERS]

    out: list[str] = list(ranking.rank(primary))[:limit]
    # Operational fill (Quantity, Freight) only dilutes the row when the strategic set is thin.
    # A tight strategic row (Revenue + core counts) is better than padding it with operational
    # volume just to hit `limit`.
    if len(out) < _MIN_STRATEGIC_KPIS:
        for name in ranking.rank(fill):
            if name not in out:
                out.append(name)
            if len(out) >= limit:
                break
    return out[:limit]


# ── section planning ──────────────────────────────────────────────────────────────

def plan_sections(
    intent: DashboardIntent, model: SemanticModel, catalog: MetricCatalog,
    ranking: MetricRanking, findings,
) -> SectionPlan:
    """Score every requested theme (intent_priority × model_support) → an ordered,
    deduplicated section plan with prompt coverage."""
    roles = {p.role for p in ranking.profiles}
    n_strategic_currency = sum(
        1 for p in ranking.profiles
        if p.role in (MetricRole.DERIVED_STRATEGIC, MetricRole.CURRENCY_ADDITIVE))
    has_time = _has_time(model)
    has_forecast_target = any(p.forecast_target for p in ranking.profiles)
    reach_dims = _reachable_categorical_dims(model)
    sev = {str(getattr(f, "severity", "")).lower() for f in (findings or [])}
    has_findings = bool(findings)

    # accumulate by section id (themes can merge into one section)
    acc: dict[str, PlannedSection] = {}
    requested = [t.value for t in intent.themes]
    covered: set[str] = set()

    for theme in intent.themes:
        sid, title, desc, weight = _THEME_SECTION[theme]
        explicit = theme.value in intent.matched
        intent_priority = round(weight * (1.0 if explicit else 0.55), 4)
        support = _model_support(theme, model, roles, n_strategic_currency, has_time,
                                 has_forecast_target, reach_dims, sev, has_findings)
        score = round(intent_priority * support, 4)
        if support > 0:
            covered.add(theme.value)

        existing = acc.get(sid)
        if existing is None or score > existing.score:
            acc[sid] = PlannedSection(
                id=sid, title=title, description=desc, theme=theme.value,
                intent_priority=intent_priority, model_support=round(support, 3),
                score=score, supported=support > 0,
                matched_token=intent.matched.get(theme.value),
            )

    sections = sorted(acc.values(), key=lambda s: _SECTION_ORDER.index(s.id)
                      if s.id in _SECTION_ORDER else 99)
    coverage = round(len(covered) / len(requested), 3) if requested else 0.0
    return SectionPlan(
        sections=sections, requested_themes=requested,
        covered_themes=sorted(covered), prompt_coverage=coverage,
    )


def _model_support(theme, model, roles, n_strategic_currency, has_time,
                   has_forecast_target, reach_dims, sev, has_findings) -> float:
    """0–1 — can the semantic model actually answer this theme? Role/structure based."""
    T = DashboardTheme
    has_strategic = bool({MetricRole.DERIVED_STRATEGIC, MetricRole.CURRENCY_ADDITIVE} & roles)

    if theme is T.REVENUE:
        return 1.0 if has_strategic else (0.6 if MetricRole.OPERATIONAL_VOLUME in roles else 0.0)
    if theme is T.GROWTH:
        if has_time and has_strategic:
            return 1.0
        return 0.6 if (has_time and MetricRole.OPERATIONAL_VOLUME in roles) else 0.0
    if theme is T.PROFITABILITY:
        # A real profit/margin must exist — that means ≥2 strategic-currency measures
        # (Revenue AND Profit/Contribution, which only appear when a cost is known). A
        # revenue-only model (e.g. Northwind has no cost) genuinely can't show
        # profitability, and we must not fake a section. A lone ratio like "Average Value
        # per Unit" is NOT profitability.
        return 1.0 if n_strategic_currency >= 2 else 0.0
    if theme is T.INVENTORY:
        return 1.0 if MetricRole.INVENTORY_LEVEL in roles else 0.0
    if theme is T.FORECAST:
        return 1.0 if has_forecast_target else 0.0
    if theme in (T.CUSTOMER, T.PRODUCT):
        return _theme_dim_support(theme, model, reach_dims)
    if theme is T.RISK:
        if sev & _NEGATIVE_SEVERITY:
            return 1.0
        return 0.7 if has_findings else 0.0
    if theme is T.OPPORTUNITY:
        return 0.85 if has_findings else 0.0
    return 0.0


def _theme_dim_support(theme: DashboardTheme, model: SemanticModel, reach_dims) -> float:
    """A breakdown theme is fully supported when a reachable dimension (or its owning
    entity) matches the theme's business vocabulary — "customer" → the Customers entity,
    "product" → Products — and partially supported when any reachable dimension exists
    (we can still break a strategic measure down by *something*)."""
    keywords = dict(_THEME_LEXICON)[theme]
    for d in reach_dims:
        ent = model.entity(d.ref.table) if d.ref else None
        hay = (d.name + " " + (ent.name if ent else "")).lower()
        if any(_kw_match(hay, kw) for kw in keywords):
            return 1.0
    return 0.5 if reach_dims else 0.0


# ── model probes (structure only) ─────────────────────────────────────────────────

def _has_time(model: SemanticModel) -> bool:
    from semantic_cognition_adapter.selectors import primary_time_dimension
    return primary_time_dimension(model) is not None


def _reachable_categorical_dims(model: SemanticModel) -> list:
    """Reachable, fan-safe, non-time categorical/geographic dimensions (the legitimate
    breakdown axes). Reuses the selector's reachable+quality set so support assessment and
    actual rendering agree."""
    from semantic_cognition_adapter.selectors import focus_dimensions
    names = set(focus_dimensions(model, limit=50))
    return [d for d in model.all_dimensions()
            if d.name in names and d.kind in ("categorical", "geographic")
            and not d.is_high_cardinality]
