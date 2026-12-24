"""
Intent-aware widget planner (Phase 22.5, slice 4).

This is the WidgetIntentMap: for each *supported* section theme it emits an ordered set of
concrete widget specs — the dashboard analogue of choosing the right chart for the right
question. It is a pure planning function (no query execution): it decides WHAT each
section should contain, the builder materialises + validates it.

It consumes the whole Phase-22 runtime so a section is built from real semantic facts:
  • Metric Intelligence — strategic-first measure selection (Revenue/Profit/Margin lead;
    Unit Price/Quantity never lead a section);
  • Time Intelligence    — growth KPIs carry YoY/QoQ deltas;
  • Count Measures       — "Customer Growth" = the customer count over time;
  • Forecasting          — the forecast section uses the Mamba-backed forecast widget;
  • Narrative Polarity   — risk vs opportunity insights are split by finding polarity;
  • Drill Intelligence   — top/bottom contributors break down by the entity's label level.

Every theme records why each widget was selected or rejected (explainability, req #9), and
a theme whose widgets can't be supported produces an empty plan — never a fake section.
Connector-agnostic: all resolution is by metric role / dimension reachability / vocabulary.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from metric_engine.models import Additivity, MetricCatalog
from metric_intelligence.models import MetricRanking, MetricRole
from semantic_model.models import SemanticModel

from .intent import _THEME_LEXICON, _kw_match
from .models import DashboardIntent, DashboardTheme


class WidgetSpec(BaseModel):
    """A concrete widget intent the builder will materialise (and validate)."""
    kind: str                       # kpi | chart | forecast | insight | concentration | projection
    label: str                      # the intent label (e.g. "Top Products", "Customer Growth")
    measure: str | None = None
    dimension: str | None = None
    chart_type: str | None = None
    is_time: bool = False
    direction: str = "desc"         # desc = top, asc = bottom
    limit: int | None = None
    growth: bool = False            # KPI shows its time-intelligence delta
    # carried straight onto insight widgets (risk/opportunity drivers)
    title: str | None = None
    text: str | None = None
    severity: str | None = None
    tags: list[str] = Field(default_factory=list)


class RejectedWidget(BaseModel):
    label: str
    reason: str


class SectionWidgetPlan(BaseModel):
    """A section's resolved widgets + explainability (req #9)."""
    section_id: str
    theme: str
    support_score: float = 0.0
    specs: list[WidgetSpec] = Field(default_factory=list)
    rejected: list[RejectedWidget] = Field(default_factory=list)
    reason: str = ""


# ── resolved model context (computed once, shared by all theme planners) ───────────

class WidgetContext(BaseModel):
    model_config = {"arbitrary_types_allowed": True}
    headline: str | None = None             # Revenue (top strategic)
    secondary: str | None = None            # next strategic (e.g. another currency / volume)
    profit: str | None = None               # a non-revenue strategic-currency measure
    margin: str | None = None               # top ratio measure
    counts: dict[str, str] = Field(default_factory=dict)   # theme value → count measure
    inventory: list[str] = Field(default_factory=list)     # inventory-level measures
    reorder: str | None = None
    forecast_target: str | None = None
    time_dim: str | None = None
    preferred_dims: list[str] = Field(default_factory=list)   # studio focus dimensions


def build_context(model, catalog, ranking, time_dim, preferred_dims=None, adapter=None) -> WidgetContext:
    profiles = ranking.profiles
    strat = [p for p in sorted(profiles, key=lambda p: (-p.importance_score, p.name))
             if p.tier == 1]
    headline = strat[0].name if strat else None
    # v2.0 Task 1/2 — this was an independent ranking system that never consulted the Executive
    # Metric Hierarchy classifier at all: a purely statistical tier-1 pick, with no protection
    # against an unauthored raw currency/cost metric outranking a genuinely more important
    # authored ratio KPI. Route through the same gate every other headline decision uses, so this
    # dashboard-section headline can't diverge from the pipeline's one deterministic ranking.
    if headline:
        try:
            from executive_metric_intelligence import hierarchy_preferred_headline
            replacement = hierarchy_preferred_headline(profiles, headline, adapter)
            if replacement:
                headline = replacement
        except Exception:                                             # pragma: no cover
            pass
    rest = [p for p in strat if p.name != headline]
    secondary = rest[0].name if rest else None
    # profit = the highest-scoring strategic currency that isn't the headline (Revenue)
    profit = next((p.name for p in rest), None)
    ratios = [p for p in sorted(profiles, key=lambda p: (-p.importance_score, p.name))
              if p.role is MetricRole.RATIO]
    margin = ratios[0].name if ratios else None
    inventory = [p.name for p in profiles if p.role is MetricRole.INVENTORY_LEVEL]
    reorder = next((n for n in inventory if "reorder" in n.lower()), None)
    forecast_target = next((p.name for p in sorted(profiles, key=lambda p: -p.importance_score)
                            if p.forecast_target), None)
    # count measures keyed by the theme vocabulary they belong to (Customer/Product…)
    counts: dict[str, str] = {}
    for p in profiles:
        if p.role is not MetricRole.COUNT:
            continue
        for theme, kws in _THEME_LEXICON:
            if any(_kw_match(p.name.lower(), kw) for kw in kws):
                counts.setdefault(theme.value, p.name)
    return WidgetContext(
        headline=headline, secondary=secondary, profit=profit, margin=margin,
        counts=counts, inventory=inventory, reorder=reorder,
        forecast_target=forecast_target, time_dim=time_dim,
        preferred_dims=list(preferred_dims or []))


# ── per-theme widget intent map ───────────────────────────────────────────────────

def plan_section_widgets(
    theme: DashboardTheme, section_id: str, support_score: float,
    model: SemanticModel, catalog: MetricCatalog, ranking: MetricRanking,
    intent: DashboardIntent, ctx: WidgetContext, findings, graph=None,
) -> SectionWidgetPlan:
    plan = SectionWidgetPlan(section_id=section_id, theme=theme.value, support_score=support_score)
    T = DashboardTheme
    dispatch = {
        T.GROWTH: _growth, T.CUSTOMER: _customer, T.PRODUCT: _product,
        T.PROFITABILITY: _profitability, T.INVENTORY: _inventory,
        T.FORECAST: _forecast, T.RISK: _risk, T.OPPORTUNITY: _opportunity,
    }
    fn = dispatch.get(theme)
    if fn is not None:
        fn(plan, model, catalog, ranking, intent, ctx, findings, graph)
    if not plan.reason:
        plan.reason = (f"{len(plan.specs)} widget(s) selected from {theme.value} intent map"
                       if plan.specs else f"no supportable {theme.value} widgets")
    return plan


def _growth(plan, model, catalog, ranking, intent, ctx, findings, graph):
    if ctx.headline and ctx.time_dim:
        plan.specs.append(WidgetSpec(kind="kpi", label="Growth KPI", measure=ctx.headline, growth=True))
        plan.specs.append(WidgetSpec(kind="chart", label="Trend Chart", measure=ctx.headline,
                                     dimension=ctx.time_dim, chart_type="line", is_time=True))
        if ctx.secondary:
            plan.specs.append(WidgetSpec(kind="kpi", label="Time Comparison",
                                         measure=ctx.secondary, growth=True))
    else:
        plan.rejected.append(RejectedWidget(label="Growth", reason="no time spine + strategic measure"))


def _customer(plan, model, catalog, ranking, intent, ctx, findings, graph):
    cust_dim = (_matching_preferred(DashboardTheme.CUSTOMER, ctx, model)
                or _entity_label_dim(DashboardTheme.CUSTOMER, model))
    geo_dim = _theme_breakdown_dim(DashboardTheme.CUSTOMER, model, ranking)
    if ctx.headline and cust_dim:
        plan.specs.append(WidgetSpec(kind="chart", label="Customer Contribution",
                                     measure=ctx.headline, dimension=cust_dim,
                                     chart_type="bar", direction="desc", limit=10))
        plan.specs.append(WidgetSpec(kind="concentration", label="Concentration",
                                     measure=ctx.headline, dimension=cust_dim, limit=5))
    elif ctx.headline and geo_dim:
        plan.specs.append(WidgetSpec(kind="chart", label="Customer Contribution",
                                     measure=ctx.headline, dimension=geo_dim,
                                     chart_type="bar", direction="desc", limit=12))
    else:
        plan.rejected.append(RejectedWidget(label="Customer Contribution",
                                            reason="no customer dimension reachable"))
    cc = ctx.counts.get(DashboardTheme.CUSTOMER.value)
    if cc:
        plan.specs.append(WidgetSpec(kind="kpi", label="Customer Growth", measure=cc, growth=True))
    else:
        plan.rejected.append(RejectedWidget(label="Customer Growth", reason="no customer count measure"))


def _product(plan, model, catalog, ranking, intent, ctx, findings, graph):
    prod_dim = (_matching_preferred(DashboardTheme.PRODUCT, ctx, model)
                or _entity_label_dim(DashboardTheme.PRODUCT, model)
                or _theme_breakdown_dim(DashboardTheme.PRODUCT, model, ranking))
    if ctx.headline and prod_dim:
        plan.specs.append(WidgetSpec(kind="chart", label="Top Products", measure=ctx.headline,
                                     dimension=prod_dim, chart_type="bar", direction="desc", limit=10))
    else:
        plan.rejected.append(RejectedWidget(label="Top Products", reason="no product dimension reachable"))
    pc = ctx.counts.get(DashboardTheme.PRODUCT.value)
    if pc:
        plan.specs.append(WidgetSpec(kind="kpi", label="Product Count", measure=pc))


def _profitability(plan, model, catalog, ranking, intent, ctx, findings, graph):
    if not ctx.profit and not ctx.margin:
        plan.rejected.append(RejectedWidget(label="Profitability",
                                            reason="no profit/margin measure (model has no cost)"))
        plan.reason = "profitability not supported — no profit/margin measure"
        return
    if ctx.profit:
        plan.specs.append(WidgetSpec(kind="kpi", label="Profit", measure=ctx.profit, growth=True))
    if ctx.margin:
        plan.specs.append(WidgetSpec(kind="kpi", label="Margin", measure=ctx.margin))
    prof_dim = _entity_label_dim(DashboardTheme.PRODUCT, model) \
        or _theme_breakdown_dim(DashboardTheme.PRODUCT, model, ranking)
    contrib = ctx.profit or ctx.headline
    if contrib and prof_dim:
        plan.specs.append(WidgetSpec(kind="chart", label="Top Contributors", measure=contrib,
                                     dimension=prof_dim, chart_type="bar", direction="desc", limit=10))
        plan.specs.append(WidgetSpec(kind="chart", label="Bottom Contributors", measure=contrib,
                                     dimension=prof_dim, chart_type="bar", direction="asc", limit=10))


def _inventory(plan, model, catalog, ranking, intent, ctx, findings, graph):
    if not ctx.inventory:
        plan.rejected.append(RejectedWidget(label="Inventory", reason="no stock-level measure"))
        plan.reason = "inventory not supported — no stock-level measure"
        return
    level = ctx.inventory[0]
    plan.specs.append(WidgetSpec(kind="kpi", label="Inventory Level", measure=level))
    if ctx.reorder and ctx.reorder != level:
        plan.specs.append(WidgetSpec(kind="kpi", label="Reorder Level", measure=ctx.reorder))
    else:
        plan.rejected.append(RejectedWidget(label="Reorder Risk",
                                            reason="no reorder-threshold measure"))
    dist_dim = _theme_breakdown_dim(DashboardTheme.PRODUCT, model, ranking) \
        or _theme_breakdown_dim(DashboardTheme.INVENTORY, model, ranking)
    if dist_dim:
        plan.specs.append(WidgetSpec(kind="chart", label="Stock Distribution", measure=level,
                                     dimension=dist_dim, chart_type="bar", direction="desc", limit=12))


def _forecast(plan, model, catalog, ranking, intent, ctx, findings, graph):
    if not (ctx.forecast_target and ctx.time_dim):
        plan.rejected.append(RejectedWidget(label="Forecast",
                                            reason="no additive measure on a time spine"))
        plan.reason = "forecast not supported — no forecastable measure"
        return
    m = ctx.forecast_target
    plan.specs.append(WidgetSpec(kind="forecast", label="Forecast Chart", measure=m,
                                 dimension=ctx.time_dim))                 # + confidence band
    plan.specs.append(WidgetSpec(kind="kpi", label="Forecast KPI", measure=m, growth=True))
    plan.specs.append(WidgetSpec(kind="projection", label="Projected Growth", measure=m))


def _risk(plan, model, catalog, ranking, intent, ctx, findings, graph):
    neg = _findings_by_polarity(findings, "negative")
    if not neg:
        plan.rejected.append(RejectedWidget(label="Risk Drivers", reason="no negative findings"))
        plan.reason = "no material risks detected"
        return
    for f in neg[:3]:
        plan.specs.append(_finding_spec("Risk Driver", f))


def _opportunity(plan, model, catalog, ranking, intent, ctx, findings, graph):
    pos = _findings_by_polarity(findings, "positive")
    if not pos:
        plan.rejected.append(RejectedWidget(label="Growth Drivers", reason="no positive findings"))
        plan.reason = "no standout opportunities detected"
        return
    for f in pos[:3]:
        plan.specs.append(_finding_spec("Growth Driver", f))


# ── helpers ───────────────────────────────────────────────────────────────────────

def _finding_spec(label, f) -> WidgetSpec:
    return WidgetSpec(
        kind="insight", label=label,
        title=getattr(f, "title", None) or label,
        text=getattr(f, "detail", "") or "",
        severity=getattr(f, "severity", None),
        tags=[t for t in (getattr(f, "column", None), getattr(f, "dimension", None)) if t],
    )


def _findings_by_polarity(findings, want: str) -> list:
    from narrative_polarity.engine import _finding_polarity
    from narrative_polarity.models import Polarity

    target = Polarity.NEGATIVE if want == "negative" else Polarity.POSITIVE
    out = []
    for f in (findings or []):
        if getattr(f, "kind", "") == "forecast":
            continue
        if _finding_polarity(f) is target:
            out.append(f)
    return out


def _matching_preferred(theme: DashboardTheme, ctx: WidgetContext, model: SemanticModel) -> str | None:
    """A studio focus dimension (e.g. "Segment") that belongs to this theme's vocabulary
    overrides the section's default breakdown — an explicit user instruction wins."""
    if not ctx.preferred_dims:
        return None
    from semantic_cognition_adapter.selectors import focus_dimensions
    reach = set(focus_dimensions(model, limit=60))
    dim_index = {d.name: d for d in model.all_dimensions()}
    keywords = dict(_THEME_LEXICON)[theme]
    for name in ctx.preferred_dims:
        d = dim_index.get(name)
        if d is None or name not in reach:
            continue
        ent = model.entity(d.ref.table) if d.ref else None
        hay = (name + " " + (ent.name if ent else "")).lower()
        if any(_kw_match(hay, kw) for kw in keywords):
            return name
    return None


def _entity_label_dim(theme: DashboardTheme, model: SemanticModel) -> str | None:
    """The natural per-entity label level for a theme (Customer Company Name, Product Name)
    — the right axis for a top-N contribution/contributor breakdown. High cardinality is
    fine here because the chart is limited to the top/bottom N."""
    keywords = dict(_THEME_LEXICON)[theme]
    ent = next((e for e in model.entities
                if any(_kw_match(e.name.lower(), kw) for kw in keywords)), None)
    if ent is None:
        return None
    label_tokens = ("name", "title", "label")
    for tok in label_tokens:
        for d in ent.dimensions:
            col = (d.ref.column if d.ref else d.name).lower()
            # A column literally named *Name/Title* is the entity's label even when it's
            # high-cardinality or typed descriptive — it's the right axis for a top-N
            # contribution chart. Only an identifier (the PK) is excluded.
            if tok in col and d.kind != "identifier":
                return d.name
    for d in ent.dimensions:
        if d.kind in ("categorical", "geographic"):
            return d.name
    return None


def _theme_breakdown_dim(theme: DashboardTheme, model: SemanticModel, ranking) -> str | None:
    """The best reachable, fan-safe, low-card breakdown dimension matching a theme's
    vocabulary (e.g. Category for product, Country for customer); else the top-quality
    reachable dimension."""
    from semantic_cognition_adapter.selectors import focus_dimensions
    from semantic_validation.dimension_quality import score_dimension

    names = list(focus_dimensions(model, limit=60))
    dim_index = {d.name: d for d in model.all_dimensions()}
    keywords = dict(_THEME_LEXICON)[theme]
    ranked = sorted((dim_index[n] for n in names if n in dim_index),
                    key=lambda d: -score_dimension(d))
    for d in ranked:
        ent = model.entity(d.ref.table) if d.ref else None
        hay = (d.name + " " + (ent.name if ent else "")).lower()
        if any(_kw_match(hay, kw) for kw in keywords):
            return d.name
    return ranked[0].name if ranked else None
