"""
Phase 29A.1 — the Figure Registry.

The single canonical store of every board-level scalar figure. Each figure is computed ONCE
from validated semantic-runtime outputs (the YoY findings and the ForecastOrchestrator result)
and read by every surface via its id. No dashboard, memo, or slide may compute a board number
independently — they look it up. This makes the C1 / C2 contradictions impossible by
construction (memo +0.2% vs narrative +30.8%, deck forecasting Quantity vs Revenue).

Canonical sources (reused, never recomputed):
  - YoY value + delta_pct  ← FindingDTO (value_raw=current, magnitude_pct=YoY), which is itself
                              produced from time_intelligence.SemanticTimeComparison.
  - forecast value/growth/horizon/confidence/scenarios ← ForecastResult (ForecastOrchestrator).
"""
from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field


class Figure(BaseModel):
    """One canonical board figure. Every surface renders THIS, never its own computation."""
    id: str
    metric: str
    value: float | None = None
    value_format: str = "number"            # number | currency | percent
    period: str = "YoY"                     # timeframe label for `delta_pct` (trailing)
    delta: float | None = None
    delta_pct: float | None = None
    forecast_value: float | None = None
    forecast_growth: float | None = None
    forecast_horizon: int | None = None
    forecast_grain: str = "month"
    confidence: float | None = None
    quality_label: str | None = None
    scenario_best: float | None = None
    scenario_worst: float | None = None
    # Phase 66B — Business Plausibility. ``None`` by default (byte-identical for every existing
    # consumer). Set only when ``business_plausibility.constraints.sanitize_invalid_figures`` finds
    # this figure's value outside its plausible range; a consumer that checks it can render the
    # message below instead of the (suppressed) numeric value.
    invalid_reason: str | None = None


class FigureRegistry(BaseModel):
    """All board figures, keyed by metric name, plus the designated lead forecast metric."""
    figures: dict[str, Figure] = Field(default_factory=dict)
    lead_forecast_metric: str | None = None

    def get(self, metric: str | None) -> Figure | None:
        return self.figures.get(metric) if metric else None

    def by_id(self, figure_id: str) -> Figure | None:
        return next((f for f in self.figures.values() if f.id == figure_id), None)

    def lead_forecast(self) -> Figure | None:
        return self.get(self.lead_forecast_metric)

    def ids(self) -> list[str]:
        return [f.id for f in self.figures.values()]


def _slug(metric: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (metric or "").lower()).strip("_") or "figure"


def _num(v) -> float | None:
    return round(v, 1) if isinstance(v, (int, float)) else None


def build_figure_registry(findings, forecasts: dict | None, ranking=None,
                          values: dict | None = None, adapter=None) -> FigureRegistry:
    """Build the registry from existing outputs only — YoY from findings, forward from forecasts,
    and the canonical current TOTAL from `values` (one batched semantic query, computed once).

    Args:
        findings:  list[FindingDTO] (each kpi_move/​signal finding carries value_raw + magnitude_pct).
        forecasts: dict[metric, ForecastResult] from the ForecastOrchestrator.
        ranking:   optional MetricRanking — supplies the value format + the lead forecast pick.
        values:    optional dict[metric, total] — the canonical period total per measure (from the
                   semantic runtime). Used as the figure value so every surface shows the same total.
        adapter:   optional Phase 54B Narrative Adapter (v2.0 Task 1/2) — when available, lets
                   ``_lead_forecast_metric`` consult authored KPI importance, not just the raw
                   metric_intelligence tier, for the lead forecast pick.
    """
    forecasts = forecasts or {}
    values = values or {}

    # Canonical YoY per metric: the kpi_move finding ONLY. A `signal` finding's magnitude is a
    # CONTRIBUTION SHARE ("Revenue led by Western Europe 31%"), NOT a period change — taking it as
    # the YoY delta mislabels a share as growth (Phase 29B.1 bug fix). kpi_move = the time signal.
    yoy: dict[str, tuple] = {}
    for f in findings or []:
        col = getattr(f, "column", None)
        if not col or col in yoy:
            continue
        if getattr(f, "kind", None) == "kpi_move":
            yoy[col] = (getattr(f, "value_raw", None), getattr(f, "magnitude_pct", None))

    metrics = set(yoy) | set(forecasts) | set(values)
    figures: dict[str, Figure] = {}
    for m in metrics:
        finding_val, delta_pct = yoy.get(m, (None, None))
        # Prefer the canonical total; fall back to the finding's current value.
        value = values.get(m) if values.get(m) is not None else finding_val
        fc = forecasts.get(m)
        fmt = "number"
        if ranking is not None:
            prof = ranking.profile(m)
            fmt = getattr(prof, "format_hint", "number") if prof else "number"
        figures[m] = Figure(
            id=_slug(m),
            metric=m,
            value=value,
            value_format=fmt,
            period="YoY",
            delta_pct=_num(delta_pct),
            forecast_value=getattr(fc, "projected_value", None) if fc else None,
            forecast_growth=_num(getattr(fc, "projected_growth_pct", None)) if fc else None,
            forecast_horizon=getattr(fc, "horizon", None) if fc else None,
            forecast_grain=getattr(fc, "grain", "month") if fc else "month",
            confidence=round(getattr(fc, "confidence", 0.0), 3) if fc else None,
            quality_label=getattr(fc, "quality_label", None) if fc else None,
            scenario_best=getattr(fc, "scenario_best", None) if fc else None,
            scenario_worst=getattr(fc, "scenario_worst", None) if fc else None,
        )

    return FigureRegistry(figures=figures,
                          lead_forecast_metric=_lead_forecast_metric(forecasts, ranking, adapter))


# ── Phase 29A.2 — the rendered manifest ────────────────────────────────────────

class ManifestEntry(BaseModel):
    """One board figure a surface rendered — the canonical values it claims to show.
    Emitted at render time (same operation as rendering); the gate compares it to the registry."""
    figure_id: str
    metric: str
    value: float | None = None
    delta_pct: float | None = None
    forecast_value: float | None = None
    forecast_growth: float | None = None
    forecast_horizon: int | None = None
    role: str = "value"                     # value | forecast


def render_figure(registry: FigureRegistry | None, metric: str, *, role: str = "value"):
    """The single render+emit primitive: returns (figure, manifest_entry). A surface cannot
    obtain a board figure's values without also producing its manifest entry."""
    fig = registry.get(metric) if registry is not None else None
    if fig is None:
        return None, None
    entry = ManifestEntry(
        figure_id=fig.id, metric=fig.metric, value=fig.value, delta_pct=fig.delta_pct,
        forecast_value=fig.forecast_value, forecast_growth=fig.forecast_growth,
        forecast_horizon=fig.forecast_horizon, role=role,
    )
    return fig, entry


def manifest_for(registry: FigureRegistry | None, metrics, *, include_lead_forecast: bool = True) -> list[ManifestEntry]:
    """Build manifest entries for the metrics a surface rendered, plus the lead forecast figure."""
    entries: list[ManifestEntry] = []
    seen: set = set()
    for m in metrics:
        if m in seen:
            continue
        _, e = render_figure(registry, m, role="value")
        if e is not None:
            entries.append(e)
            seen.add(m)
    if include_lead_forecast and registry is not None and registry.lead_forecast_metric:
        _, e = render_figure(registry, registry.lead_forecast_metric, role="forecast")
        if e is not None:
            entries.append(e)
    return entries


def _figure_ids_in(obj):
    """Walk a rendered schema and yield every figureId a surface stamped on a rendered object."""
    if isinstance(obj, dict):
        fid = obj.get("figureId")
        if fid:
            yield fid
        for v in obj.values():
            yield from _figure_ids_in(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _figure_ids_in(v)


def stamp_rendered_figures(schema: dict, registry: FigureRegistry | None) -> None:
    """Stamp schema["renderedFigures"] automatically from the figureIds the surface rendered —
    no manual manifest. A board figure rendered with a figureId MUST appear here."""
    if registry is None or not isinstance(schema, dict):
        return
    metrics: list[str] = []
    for fid in set(_figure_ids_in(schema)):
        f = registry.by_id(fid)
        if f is not None:
            metrics.append(f.metric)
    schema["renderedFigures"] = [e.model_dump() for e in manifest_for(registry, metrics)]


def _lead_forecast_metric(forecasts: dict, ranking, adapter=None) -> str | None:
    """The strategic forecast that leads the deck/outlook. Same priority the insights/narratives
    use — the Executive Metric Hierarchy classifier, not a raw metric_intelligence tier sort.

    v2.0 Task 1/2 — found live: the previous version picked the top tier-1-with-a-forecast
    measure and returned IMMEDIATELY, never consulting ``classify_metric`` at all in that (common)
    branch — a raw currency/cost tier-1 measure with a forecast won outright, unauthored-tier-fallback
    bias and all (see ``EXECUTIVE_KPI_SELECTION_AUDIT.md``). The classifier is now consulted on
    every candidate up front, with ``hierarchy_preferred_headline`` used to prefer a genuinely
    higher-class forecasted metric over the raw statistical default — the same one deterministic
    ranking every other headline decision in the pipeline now uses. Non-fatal: any failure falls
    back to the prior tier-1/first-key behavior."""
    if not forecasts:
        return None
    if ranking is not None:
        strat = sorted(
            (p for p in ranking.profiles if p.tier == 1 and p.name in forecasts),
            key=lambda p: (-p.importance_score, p.name),
        )
        default = strat[0].name if strat else None
        try:
            from executive_metric_intelligence import MetricClass, classify_metric, hierarchy_preferred_headline
            forecasted_profiles = [p for p in ranking.profiles if p.name in forecasts]
            if default is not None:
                replacement = hierarchy_preferred_headline(forecasted_profiles, default, adapter)
                if replacement:
                    return replacement
                return default
            non_structural = [
                m for m in forecasts
                if classify_metric(m, ranking.profile(m), adapter).metric_class
                not in (MetricClass.STRUCTURAL, MetricClass.TECHNICAL)
            ]
            if non_structural:
                ordered = ranking.rank(non_structural)
                if ordered:
                    return ordered[0]
        except Exception:
            if default:
                return default
    return next(iter(forecasts))
