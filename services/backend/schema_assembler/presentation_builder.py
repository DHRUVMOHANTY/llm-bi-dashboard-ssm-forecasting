"""
Builds a PresentationSchema dict deterministically from SemanticMetadata + computed data.

Slide order is verbosity-aware:
  minimal  → hero → kpi → chart_0
  medium   → + chart_1 → forecast (if available) → insights
  detailed → + narrative → recommendations → summary

Natural-language fields start with fallback values.
Call slot_presentation_text() after transformer inference to upgrade them.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any

import pandas as pd

from semantic_parser.models import ChartType, NarrativeSignalType, SemanticMetadata
from schema_assembler.cognition import CognitionProfile, get_profile
from schema_assembler.data_computer import (
    compute_chart_data,
    compute_forecast_data,
    compute_kpi_data,
)
from schema_assembler.narrative_planner import (
    Archetype,
    Finding,
    SlideBlueprint,
    extract_findings,
    plan_slides,
    resolve_archetype,
    score_for_column,
)
from schema_assembler.visual_intelligence import compute_visual_intent

logger = logging.getLogger(__name__)

# DS V3: the default deck register is the light 'Boardroom' system (McKinsey/board). Generic and
# professional verticals resolve to it; the deliberate investor (pitch) and creative verticals keep
# their dramatic registers as an opt-in choice.
_INDUSTRY_THEME: dict[str, str] = {
    "energy":     "boardroom_light",
    "petroleum":  "boardroom_light",
    "oil":        "boardroom_light",
    "retail":     "investor_pitch",
    "finance":    "investor_pitch",
    "banking":    "investor_pitch",
    "tech":       "boardroom_light",
    "software":   "boardroom_light",
    "consulting": "boardroom_light",
    "healthcare": "canva_creative",
    "education":  "canva_creative",
    "marketing":  "canva_creative",
}

_SEVERITY_MAP: dict[str, str] = {
    "growth_leader":    "positive",
    "top_performer":    "positive",
    "decline_risk":     "negative",
    "bottom_performer": "negative",
    "outlier_high":     "warning",
    "outlier_low":      "warning",
    "anomaly":          "warning",
    "correlation":      "info",
    "seasonal_peak":    "info",
}

# Chart types supported by the presentation slide renderer
_PRES_CHART_TYPES = frozenset({"line", "bar", "donut", "area", "stacked_bar", "bar_horizontal"})


def safe_dataset_slug(dataset_id: str) -> str:
    """A URL-safe AND dataset-UNIQUE id fragment from a dataset identifier.

    Two concerns, both load-bearing:
      * Route-safe (Phase 30.5): CSV uploads pass the FILE PATH (e.g. ``/tmp/x/Sample Superstore.csv``);
        slicing it raw produced ids with slashes/spaces that broke the ``/presentation/[id]`` route → 404.
      * Dataset-unique (Phase 30.6): using only the basename made two different datasets that share a
        filename (``/a/Sample - Superstore.csv`` and ``/b/Sample - Superstore.csv``) — or an empty name —
        collapse to the SAME id, so one dataset's presentation/memo overwrote/served another's content
        (cross-dataset contamination). A short hash of the FULL identity disambiguates them.

    Returns ``<readable-basename>-<hash>`` — readable, route-safe, and unique per source."""
    import hashlib
    import os
    full = str(dataset_id or "")
    base = os.path.splitext(os.path.basename(full))[0]
    slug = re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")[:16] or "data"
    h = hashlib.sha1(full.encode("utf-8")).hexdigest()[:6] if full else "000000"
    return f"{slug}-{h}"

# Rejects LLM text that contains raw column names (word_word pattern)
_COLUMN_ECHO_RE = re.compile(r"\b[A-Za-z]+_[A-Za-z]")

# Deterministic recommendation text keyed by NarrativeSignalType
_REC_DESCRIPTIONS: dict[str, str] = {
    "growth_leader":    "Accelerate {col} investment to sustain the growth momentum and maximise peak-period returns.",
    "top_performer":    "Replicate the {col} success model across lower-performing regions or segments.",
    "decline_risk":     "Launch a targeted {col} recovery programme — investigate root causes and set measurable milestones.",
    "bottom_performer": "Conduct an operational review of {col} to identify underperformance drivers and corrective actions.",
    "outlier_high":     "Expand {col} capacity now to capture the high-value demand opportunity before it normalises.",
    "outlier_low":      "Investigate {col} below-baseline performance and implement a structured improvement plan.",
    "seasonal_peak":    "Align {col} inventory and staffing with identified seasonal demand peaks to reduce lost sales.",
    "anomaly":          "Conduct root-cause analysis on the {col} anomaly and implement controls to prevent recurrence.",
    "correlation":      "Leverage the {col} performance correlation to create compounding gains across related metrics.",
}
_REC_TITLES: dict[str, str] = {
    "growth_leader":    "Accelerate {col} Growth",
    "top_performer":    "Scale {col} Success Model",
    "decline_risk":     "Reverse {col} Decline",
    "bottom_performer": "Fix {col} Underperformance",
    "outlier_high":     "Capture {col} Opportunity",
    "outlier_low":      "Close the {col} Gap",
    "seasonal_peak":    "Plan for {col} Seasonality",
    "anomaly":          "Investigate {col} Anomaly",
    "correlation":      "Leverage {col} Correlation",
}

# Priority order: which signal types match each recommendation theme slot
_REC_THEME_PREFERENCE: list[list[str]] = [
    ["growth_leader", "top_performer", "outlier_high"],      # slot 0: growth
    ["decline_risk", "bottom_performer", "outlier_low", "anomaly"],  # slot 1: risk
    ["seasonal_peak", "correlation", "growth_leader"],       # slot 2: efficiency
]


def _pick_rec_signal(signals, theme_slot: int, exclude_cols: set | None = None):
    """Return the best NarrativeSignal for a given recommendation theme slot.

    `exclude_cols` blocks columns already used by an earlier slot so one metric can't receive
    contradictory advice across slots (e.g. "Accelerate Revenue Growth" in the growth slot AND
    "Fix Revenue Underperformance" in the risk slot)."""
    exclude_cols = exclude_cols or set()
    preferred = _REC_THEME_PREFERENCE[theme_slot]
    for pref in preferred:
        for s in signals:
            if s.signal_type.value == pref and s.column not in exclude_cols:
                return s
    # Fall back to the first signal on an unused column, then to the n-th by position.
    for s in signals:
        if s.column not in exclude_cols:
            return s
    return signals[theme_slot] if theme_slot < len(signals) else (signals[0] if signals else None)


def _build_rec_from_signal(signal, theme_slot: int, industry: str) -> tuple[str, str]:
    """Return (title, description) for a recommendation, driven by a narrative signal."""
    if signal is None:
        return f"Strategic Recommendation {theme_slot + 1}", (
            f"Review {industry} performance data and implement targeted improvement actions."
        )
    stype = signal.signal_type.value
    col = signal.column.replace("_", " ").title()
    title_tmpl = _REC_TITLES.get(stype, "Optimise {col} Performance")
    desc_tmpl = _REC_DESCRIPTIONS.get(stype, "Develop a targeted action plan to optimise {col} performance and outcomes.")
    return title_tmpl.format(col=col), desc_tmpl.format(col=col)


def _pres_theme(industry: str | None, override: str | None) -> str:
    if override:
        return override
    if industry:
        for kw, theme_id in _INDUSTRY_THEME.items():
            if kw in industry.lower():
                return theme_id
    return "boardroom_light"


def _safe_chart_type(chart_type: ChartType) -> str:
    """Map any SemanticParser ChartType to one the presentation renderer supports."""
    val = chart_type.value
    if val in _PRES_CHART_TYPES:
        return val
    # Reasonable fallbacks
    return {
        "pie":      "donut",
        "scatter":  "bar",
        "heatmap":  "bar",
        "treemap":  "bar",
        "radar":    "bar",
        "funnel":   "bar",
    }.get(val, "bar")


def _detect_currency(df, metadata) -> str:
    """Phase 34 (D3): resolve the dataset's currency from the DATA, never the OS locale.

    Windows India locale was injecting ₹ onto USD data. The trust-layer validator runs a
    schema→config→column-hint→value-range→USD priority chain; default is USD. Fails safe."""
    try:
        from trust_layer.currency_validator import detect_currency
        cols = [str(c) for c in getattr(df, "columns", [])] if df is not None else []
        schema_ccy = getattr(metadata, "currency", None) or getattr(metadata, "currency_code", None)
        return detect_currency(column_names=cols, schema_currency=schema_ccy)
    except ImportError:
        return "USD"
    except Exception:
        return "USD"


def _format_kpi_value(value: float, format_hint: str, iso_code: str = "USD") -> str:
    """Format a numeric KPI value as a human-readable display string."""
    if format_hint == "currency":
        # Phase 34 (D3): symbol comes from the detected currency (default USD '$'),
        # never a hardcoded locale symbol.
        try:
            from trust_layer.currency_validator import format_currency_value
            return format_currency_value(value, iso_code, compact=True)
        except ImportError:
            pass
        if abs(value) >= 1_000_000:
            return f"${value / 1_000_000:.1f}M"
        if abs(value) >= 1_000:
            return f"${value / 1_000:.0f}K"
        return f"${value:.0f}"
    if format_hint == "percent":
        # Canonical convention (matches the dashboard KPI contract): percent measures arrive as
        # FRACTIONS (0.1247 = 12.47%) and are scaled ×100 at render. Guard makes it idempotent so
        # an already-scaled value (12.47) is never double-counted — this is what kept Margin %
        # showing "0.1%" in the memo while the dashboard showed 12.47%.
        v = value * 100.0 if abs(value) <= 1.0 else value
        return f"{v:.1f}%"
    if format_hint == "compact":
        if abs(value) >= 1_000_000:
            return f"{value / 1_000_000:.1f}M"
        if abs(value) >= 1_000:
            return f"{value / 1_000:.0f}K"
        return str(int(value))
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.1f}K"
    return f"{value:,.2f}"


_VOLUME_KEYWORDS = frozenset({
    "liter", "litre", "liters", "litres", "volume", "unit", "units",
    "qty", "quantity", "count", "kg", "ton", "tonne", "kwh", "mwh",
})


def _kpi_unit(format_hint: str, column: str = "", iso_code: str = "USD") -> str | None:
    if format_hint == "currency":
        col_lower = column.lower()
        if any(w in col_lower for w in _VOLUME_KEYWORDS):
            return None
        return iso_code  # Phase 34 (D3): detected currency, not a hardcoded "INR"
    if format_hint == "percent":
        return "%"
    return None


# ── Per-beat slide builders ─────────────────────────────────────────────────────
# Each takes the shared build context and a SlideBlueprint, returns a slide dict.
# Slide ids are stable so slot_presentation_text() can find them after LLM inference.


def _figure_for(registry, measure):
    """The canonical Figure for a measure (Phase 29A), matched by semantic name."""
    if registry is None:
        return None
    for key in (getattr(measure, "column", None), getattr(measure, "suggested_title", None)):
        if key:
            fig = registry.get(key)
            if fig is not None:
                return fig
    return None


def _kpi_item_from_measure(df, measure, metadata, registry=None) -> dict[str, Any]:
    """Build one KPI card dict from a measure (shared by KPI grid + stat slide).

    Phase 29A.4: the value and YoY change come from the canonical Figure Registry when present —
    the deck never computes its own board YoY (that was the deck-vs-dashboard +0.2%/+30.8% split).
    """
    fig = _figure_for(registry, measure)
    if fig is not None and fig.value is not None:
        value, change, fmt = fig.value, fig.delta_pct, fig.value_format
        sparkline = None
        figure_id = fig.id
    else:
        computed = compute_kpi_data(df, measure, metadata)
        value, change, fmt = computed.value, computed.changePercent, measure.format_hint.value
        sparkline = computed.sparkline
        figure_id = None

    trend = "neutral"
    if change is not None:
        trend = "positive" if change > 0 else ("negative" if change < 0 else "neutral")
    ccy = _detect_currency(df, metadata)
    item: dict[str, Any] = {
        "label": measure.suggested_title,
        "value": _format_kpi_value(value, fmt, ccy),
        "trend": trend,
    }
    unit = _kpi_unit(fmt, measure.column, ccy)
    if unit:
        item["unit"] = unit
    if change is not None:
        item["changePercent"] = round(change, 1)
        item["timeframe"] = fig.period if fig is not None else "YoY"   # A.6: no unlabeled %
    if sparkline:
        item["sparkline"] = sparkline
    if figure_id:
        item["figureId"] = figure_id
    return item


def _build_hero_slide(arch, findings, industry, ts_phrase, dimension_count, today) -> dict[str, Any]:
    top = findings[0] if findings else None
    focus = top.title.lower() if top else "key performance metrics"
    desc = (
        f"This {industry} review{ts_phrase} centres on {focus}, "
        f"with supporting indicators across {dimension_count} dimensions."
    )
    return {
        "id": "slide_hero",
        "type": "hero",
        "title": f"{industry} Analytics Report",       # LLM overrides
        "subtitle": arch.hero_kicker,                   # LLM overrides
        "description": desc,                            # LLM overrides if quality passes
        "backgroundVisual": "executive_gradient",
        "date": today,
        "speakerNotes": "",
    }


def _build_narrative_slide(arch, findings, industry, ts_context) -> dict[str, Any]:
    ts_prefix = f" {ts_context}" if ts_context else ""
    clauses = [f.detail.rstrip(".") + "." for f in findings[:2] if f.detail]
    body = " ".join(clauses) if clauses else (
        "Performance shows measurable trends requiring strategic attention."
    )
    text = f"{arch.frame}. {industry} performance{ts_prefix} tells a clear story. {body}"
    return {
        "id": "slide_narrative",
        "type": "narrative",
        "title": arch.narrative_title,
        "text": text,                                  # LLM overrides if quality passes
        "highlights": [f.title for f in findings[:3]],
        "speakerNotes": "",
    }


def _build_stat_slide(bp, df, metadata, measure_by_col, findings) -> dict[str, Any] | None:
    """The storytelling climax — one giant number from the #1 finding."""
    if not bp.findings:
        return None
    f = bp.findings[0]
    measure = measure_by_col.get(f.column)

    if measure is not None:
        value_raw = f.value_raw if f.value_raw is not None else compute_kpi_data(df, measure, metadata).value
        ccy = _detect_currency(df, metadata)
        value = _format_kpi_value(value_raw, measure.format_hint.value, ccy)
        unit = _kpi_unit(measure.format_hint.value, measure.column, ccy)
        label = measure.suggested_title
    elif f.magnitude_pct is not None:
        value = f"{f.magnitude_pct:+.1f}%"
        unit = None
        label = f.column.replace("_", " ").title()
    else:
        return None

    trend = "positive" if (f.magnitude_pct or 0) > 0 else (
        "negative" if (f.magnitude_pct or 0) < 0 else "neutral"
    )
    _stat_title = {
        "positive": "The Standout Number",
        "negative": "The Number to Watch",
        "neutral":  "Headline Metric",
    }[trend]
    supporting = [s.title for s in findings[1:3]]
    slide: dict[str, Any] = {
        "id": "slide_stat",
        "type": "stat",
        "layout": bp.layout,
        "emphasis": bp.emphasis,
        "title": _stat_title,
        "label": label,
        "value": value,
        "trend": trend,
        "context": f.detail,                           # LLM overrides if quality passes
        "supporting": supporting,
    }
    if unit:
        slide["unit"] = unit
    if f.magnitude_pct is not None:
        slide["change"] = round(f.magnitude_pct, 1)
        # v2.0 Task 10 — "YoY" was stamped unconditionally for ANY finding kind, mislabeling a
        # contribution-share/correlation/seasonality percentage as a period-over-period change
        # (the exact "335%/267%/167% with no context" complaint). Label from the finding's own
        # kind instead — never bare, never assumed to be a time comparison it isn't.
        slide["timeframe"] = {
            "kpi_move": "YoY",
            "signal": "Contribution Share",
            "correlation": "Correlation",
            "seasonality": "Seasonality Strength",
            "forecast": "Forecast Change",
        }.get(f.kind, "Change")
    return slide


def _is_technical_measure(column: str) -> bool:
    """Phase 34.5.4 — a technical metadata column (Milliseconds/Bytes/*Id) must never reach
    an executive KPI slide. Same gate the dashboard/finding paths use; fails open."""
    try:
        from trust_layer.column_role_filter import is_technical_column
        return is_technical_column(column or "")
    except ImportError:
        return False


def _build_kpi_slide(bp, df, metadata, findings, profile, registry=None) -> dict[str, Any]:
    pool = profile.kpi_count + 2
    # Phase 34.5.4: drop technical measures (e.g. Track.Milliseconds → "1413.75M") before any
    # KPI selection — only strategic metrics may appear on the executive KPI slide.
    _eligible = [m for m in metadata.measures if not _is_technical_measure(m.column)]
    kpi_measures = [m for m in _eligible if m.is_kpi_candidate][:pool] or _eligible[:pool]
    # KPI prioritization: order by narrative importance, not source order.
    # A spotlight slide keeps a tight set; a grid carries the full profile count.
    keep = 4 if bp.layout == "spotlight" else profile.kpi_count
    kpi_measures = sorted(
        kpi_measures, key=lambda m: score_for_column(findings, m.column), reverse=True
    )[:keep]
    kpi_items = [_kpi_item_from_measure(df, m, metadata, registry) for m in kpi_measures]

    _pos = [it for it in kpi_items if it.get("trend") == "positive" and it.get("changePercent")]
    _neg = [it for it in kpi_items if it.get("trend") == "negative" and it.get("changePercent")]
    if _pos:
        subtitle = f"{_pos[0]['label']} +{abs(_pos[0]['changePercent']):.1f}%"
        if _neg:
            subtitle += f" · {_neg[0]['label']} {_neg[0]['changePercent']:.1f}%"
    elif _neg:
        subtitle = f"{_neg[0]['label']} {_neg[0]['changePercent']:.1f}% — requires attention"
    else:
        subtitle = f"Tracking {len(kpi_items)} key performance indicators"

    return {
        "id": "slide_kpi",
        "type": "kpi",
        "layout": bp.layout,
        "emphasis": bp.emphasis,
        "title": "Executive KPI Summary",
        "subtitle": subtitle,                          # LLM overrides via kpi_slide_summary
        "kpis": kpi_items,
        "speakerNotes": "",
    }


def _build_chart_slide(bp, idx, df, metadata) -> dict[str, Any] | None:
    viz = bp.viz
    if viz is None:
        return None
    chart_type_val = _safe_chart_type(viz.chart_type)
    safe_enum = ChartType(chart_type_val) if chart_type_val != viz.chart_type.value else None
    computed_chart = compute_chart_data(df, viz, metadata, override_chart_type=safe_enum)

    _m_for_y = next((m for m in metadata.measures if m.column == viz.y_column), None)
    y_label = _m_for_y.suggested_title if _m_for_y else (viz.y_column or "Value").replace("_", " ").title()
    x_label = (viz.x_column or "Category").replace("_", " ").title()
    grp_text = f" by {viz.group_by.replace('_', ' ').title()}" if viz.group_by else ""

    _desc_map = {
        "line":        f"{y_label} trend over time",
        "area":        f"{y_label} trend over time",
        "bar":         f"{y_label} comparison by {x_label}{grp_text}",
        "stacked_bar": f"{y_label} breakdown by {x_label}{grp_text}",
        "donut":       f"{y_label} distribution{grp_text}",
    }
    default_summary = _desc_map.get(chart_type_val, f"{y_label} analysis")

    slide: dict[str, Any] = {
        "id": f"slide_chart_{idx}",
        "type": "chart",
        "layout": bp.layout,
        "emphasis": bp.emphasis,
        "title": f"{y_label} Analysis",
        "chartType": chart_type_val,
        "summary": default_summary,                    # LLM overrides
        "computedData": computed_chart.to_dict(),
        "speakerNotes": "",
    }
    # If a finding backs this chart, surface it as the deterministic insight.
    if bp.findings:
        slide["insight"] = bp.findings[0].detail
    return slide


def _build_forecast_slide(df, metadata, profile, bundle=None) -> dict[str, Any] | None:
    """Phase 29A.4: the forecast slide renders the CANONICAL lead forecast from the registry —
    same metric, horizon, projection, and scenarios as the dashboard and memo. It no longer picks
    metadata.forecast_candidates[0] (which was Quantity) or run its own forecast."""
    registry = getattr(bundle, "figures", None) if bundle is not None else None
    forecasts = getattr(bundle, "forecasts", None) if bundle is not None else None
    if registry is not None and forecasts:
        metric = registry.lead_forecast_metric
        fr = forecasts.get(metric) if metric else None
        if fr is not None and getattr(fr, "renderable", False):
            horizon = getattr(fr, "horizon", 12)
            grain = getattr(fr, "grain", "month")
            g = getattr(fr, "projected_growth_pct", None)
            if isinstance(g, (int, float)):
                summary = (f"Mamba SSM projects {metric} to {'grow' if g >= 0 else 'decline'} "
                           f"{abs(g):.1f}% over the next {horizon} {grain}s.")
            else:
                summary = f"Mamba SSM projects {metric} over the next {horizon} {grain}s."
            # Phase 30: standardized forecast metadata + artifact link — identical model label
            # and horizon-in-days as the dashboard, reading the SAME ForecastResult arrays.
            from analytic_artifact import artifact_id_for, forecast_metadata
            meta = forecast_metadata(fr)
            slide: dict[str, Any] = {
                "id": "slide_forecast",
                "type": "forecast",
                "title": f"{metric} Forecast",
                "model": meta.model,
                "metric": metric,
                "forecastDays": meta.horizon_days,
                "confidenceInterval": profile.forecast_confidence_interval,
                "artifactId": artifact_id_for(metric),
                "forecastMeta": meta.model_dump(),
                "summary": summary,                    # LLM overrides if quality passes
                "computedData": {
                    "historical": list(getattr(fr, "historical", []) or []),
                    "forecast": list(getattr(fr, "forecast", []) or []),
                    "lower": list(getattr(fr, "lower", []) or []),
                    "upper": list(getattr(fr, "upper", []) or []),
                    "labels": list(getattr(fr, "labels", []) or []),
                },
                "speakerNotes": "",
                "figureId": registry.lead_forecast().id if registry.lead_forecast() else None,
            }
            if getattr(fr, "scenario_best", None) is not None:
                slide["scenarioBest"] = fr.scenario_best
            if getattr(fr, "scenario_worst", None) is not None:
                slide["scenarioWorst"] = fr.scenario_worst
            return slide

    # Legacy fallback (no bundle/registry): metadata-driven forecast candidate.
    if not metadata.forecast_candidates:
        return None
    fc = metadata.forecast_candidates[0]
    forecast_computed = compute_forecast_data(df, fc.column, metadata)
    col_title = fc.column.replace("_", " ").title()
    summary = (
        f"Mamba SSM projects {col_title} trends over the next "
        f"{fc.suggested_horizon} periods. Monitor closely to adjust strategy."
    )
    return {
        "id": "slide_forecast",
        "type": "forecast",
        "title": f"{col_title} Forecast",
        "model": "Mamba SSM",                          # Phase 30: standardized label (was "mamba_ssm")
        "metric": fc.column,
        "forecastDays": min(fc.suggested_horizon * 30, 180),
        "confidenceInterval": profile.forecast_confidence_interval,
        "summary": summary,                            # LLM overrides if quality passes
        "computedData": forecast_computed.to_dict(),
        "speakerNotes": "",
    }


def _build_insight_slide(metadata, profile) -> dict[str, Any] | None:
    if not metadata.narrative_signals:
        return None
    insight_items = [{
        "text": signal.description,
        "severity": _SEVERITY_MAP.get(signal.signal_type.value, "info"),
        "source": signal.column,
        "tags": [signal.signal_type.value],
    } for signal in metadata.narrative_signals[:profile.insight_count]]
    return {
        "id": "slide_insights",
        "type": "insight",
        "title": "Key Business Insights",
        "insights": insight_items,
        "speakerNotes": "",
    }


def _build_recommendation_slide(metadata, industry) -> dict[str, Any]:
    rec_items = []
    used_cols: set = set()
    for j in range(3):
        signal = _pick_rec_signal(metadata.narrative_signals, j, exclude_cols=used_cols)
        if signal is not None:
            used_cols.add(signal.column)
        rec_title, rec_desc = _build_rec_from_signal(signal, j, industry)
        rec_items.append({
            "title": rec_title,
            "description": rec_desc,
            "priority": "high" if j == 0 else "medium",
            "impact": "high" if j == 0 else "medium",
            "effort": "medium",
        })
    return {
        "id": "slide_recommendations",
        "type": "recommendation",
        "title": "Strategic Recommendations",
        "recommendations": rec_items,
        "speakerNotes": "",
    }


_VANITY_FINDING = (
    "average value per unit", "circuit count", "race count", "first name",
    "varies across",   # cross-sectional spread, not a trend ("Margin % varies across State")
)


def _is_vanity_finding(title: str) -> bool:
    t = (title or "").lower()
    return any(k in t for k in _VANITY_FINDING)


def _clean_takeaway(title: str) -> str:
    """Strip a trailing growth-signed magnitude like ' (+159%)' from a takeaway. On a summary
    bullet a signed percent reads as growth, but these are shares/spreads with no time basis —
    keep the metric, drop the false trend signal."""
    import re
    return re.sub(r"\s*\([+\-]\d+(?:\.\d+)?%\)\s*$", "", (title or "").strip()).strip()


def _build_summary_slide(metadata, findings, industry) -> dict[str, Any]:
    points: list[str] = []
    # Only state dataset size when the source counts are real (not the 0/4-row aggregate
    # frame that produced "Dataset: 0 records across 0 fields").
    if (metadata.row_count or 0) > 0 and (metadata.column_count or 0) > 0:
        points.append(
            f"Dataset: {metadata.row_count:,} records across {metadata.column_count} fields")
    # Prefer substantive findings; demote vanity/spread ones (AVU, "varies across", bare counts)
    # so a takeaway slide never leads with "Margin % (+159%)" (a cross-state spread, not growth).
    titled = [f for f in findings if (getattr(f, "title", "") or "").strip()]
    substantive = [f for f in titled if not _is_vanity_finding(f.title)]
    chosen = (substantive or titled)[:3]
    points += [_clean_takeaway(f.title) for f in chosen]
    # A real conclusion comes from the lead finding; never a generic "reveals measurable
    # trends" placeholder. If there is no substantive finding, omit the conclusion entirely.
    lead = next((f for f in findings if (getattr(f, "detail", "") or getattr(f, "title", "")).strip()), None)
    conclusion = (getattr(lead, "detail", "") or getattr(lead, "title", "")).strip() if lead else ""
    return {
        "id": "slide_summary",
        "type": "summary",
        "title": "Key Takeaways",
        "points": points,
        "conclusion": conclusion,
        "speakerNotes": "",
    }


# ── Phase 28 P5: NarrativeArc-authoritative deck structure ──────────────────────

# Which act each generated slide type belongs to. Situation = current state; Complication =
# the drivers / risk / evidence; Resolution = the forecast and the actions.
_SLIDE_ACT: dict[str, str] = {
    "kpi": "situation", "stat": "situation", "narrative": "situation",
    "chart": "complication", "insight": "complication",
    "forecast": "resolution", "recommendation": "resolution",
}


def _spread(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Order a bucket so no two same-type slides sit adjacent (preserves the deck's pacing
    invariant within an act)."""
    out: list[dict[str, Any]] = []
    pool = list(items)
    while pool:
        prev = out[-1].get("type") if out else None
        idx = next((i for i, s in enumerate(pool) if s.get("type") != prev), 0)
        out.append(pool.pop(idx))
    return out


def _act_section_slide(act, bundle, plan) -> dict[str, Any]:
    """A section-divider slide built directly FROM the arc act — the narrative spine. Carries
    the act's label/headline/hook plus the act's insight observations; the Resolution act also
    carries the forecast outlook and the recommendations (Phase 28 reuse, no new intelligence)."""
    insights = list(getattr(act, "insights", []) or [])
    slide: dict[str, Any] = {
        "type": "section",
        "id": f"section_{act.act_id}",
        "act": act.act_id,
        "label": act.label,
        "title": act.label,
        "headline": act.headline,
        "hook": act.narrative_hook,
        "points": [getattr(i, "observation", "") for i in insights[:3] if getattr(i, "observation", "")],
    }
    if act.act_id == "complication":
        slide["drivers"] = [getattr(i, "driver", "") for i in insights[:3] if getattr(i, "driver", "")]
    elif act.act_id == "resolution":
        fns = getattr(bundle, "forecast_narratives", None) or {}
        if fns:
            lead = next(iter(fns.values()))
            slide["forecastOutlook"] = getattr(lead, "headline", "")
            slide["forecastBase"] = getattr(lead, "base_case", "")
        recs = (getattr(plan, "recommendations", None) or []) if plan is not None else []
        if recs:
            slide["recommendations"] = [
                {"action": r.action, "expectedImpact": r.expected_impact, "urgency": r.urgency}
                for r in recs[:3]
            ]
    return slide


def _apply_arc_structure(slides: list[dict[str, Any]], bundle, plan) -> list[dict[str, Any]]:
    """Re-sequence the deck so the bundle's NarrativeArc is authoritative: hero → Situation
    section + situation slides → Complication section + slides → Resolution section + slides →
    summary. Order derives from the arc; chart selection is unchanged."""
    arc = getattr(bundle, "arc", None)
    acts = list(getattr(arc, "acts", []) or [])
    if not acts:
        return slides

    hero = next((s for s in slides if s.get("type") == "hero"), None)
    summary = next((s for s in slides if s.get("type") == "summary"), None)

    buckets: dict[str, list[dict[str, Any]]] = {"situation": [], "complication": [], "resolution": []}
    for s in slides:
        t = s.get("type")
        if t in ("hero", "summary"):
            continue
        act_id = _SLIDE_ACT.get(t, "complication")
        s["act"] = act_id
        buckets[act_id].append(s)

    ordered: list[dict[str, Any]] = []
    if hero is not None:
        hero["act"] = "situation"
        ordered.append(hero)
    for act in acts:
        ordered.append(_act_section_slide(act, bundle, plan))
        ordered.extend(_spread(buckets.get(act.act_id, [])))
    if summary is not None:
        summary["act"] = "resolution"
        ordered.append(summary)
    return ordered


# ── Main skeleton builder ──────────────────────────────────────────────────────

def build_presentation_skeleton(
    df: pd.DataFrame,
    metadata: SemanticMetadata,
    dataset_id: str,
    verbosity: str = "medium",
    theme: str | None = None,
    archetype_override: str | None = None,
    bundle: "Any | None" = None,
    plan: "Any | None" = None,
    metric: "str | None" = None,
) -> dict[str, Any]:
    """
    Build a complete PresentationSchema dict driven by the narrative planner.

    The planner scores findings, picks a story archetype, and emits a varied,
    paced slide plan; this function turns each blueprint into a slide dict using
    the existing compute_* helpers. Call slot_presentation_text() to upgrade
    natural-language fields after LLM inference.

    If a Phase 26 AnalyticsBundle is provided, the schema is enriched with the
    pre-computed 3-act narrativeArc and executiveInsights fields. The bundle's
    archetype_id also takes precedence over the locally derived archetype when
    no explicit archetype_override was supplied — this is the cross-surface
    consistency mechanism from S4.

    ``metric`` — RFC-001 (Rendering Coherence Audit, Repair Priority Item 1): the canonical,
    already-selected executive headline (``ca.metric``), passed through to both
    ``decision_layer.decision_layer_block`` calls below so the deck's decision slide and
    decisionLayer block agree with the deck's own headline text. Default ``None`` — byte-identical
    to pre-RFC-001 behavior.
    """
    profile: CognitionProfile = get_profile(verbosity)
    industry = metadata.industry_hint or "Business"
    # Detail level is part of the identity: each cognition mode is a distinct
    # artifact, so regenerating at a different level never collides in caches.
    presentation_id = f"pres-{safe_dataset_slug(dataset_id)}-{profile.level}"
    theme_id = _pres_theme(metadata.industry_hint, theme)
    today = datetime.utcnow().strftime("%B %d, %Y")
    measure_by_col = {m.column: m for m in metadata.measures}

    _ts = metadata.time_series
    ts_phrase = (
        f" spanning {_ts.date_range_days // 30} months of {_ts.frequency.value} data"
        if _ts and _ts.date_range_days else ""
    )
    ts_context = (
        f"covering {_ts.date_range_days // 30} months of data" if _ts and _ts.date_range_days else ""
    )

    # Phase 29A: the canonical registry (board figures) the deck reads from, if supplied.
    registry = getattr(bundle, "figures", None) if bundle is not None else None
    _bundle_lead_fc = None
    if registry is not None and getattr(bundle, "forecasts", None):
        _bundle_lead_fc = bundle.forecasts.get(registry.lead_forecast_metric)
    has_forecast = bool(
        metadata.forecast_candidates
        and metadata.time_series
        and metadata.time_series.is_forecast_ready
    ) or bool(_bundle_lead_fc is not None and getattr(_bundle_lead_fc, "renderable", False))

    # ── Planning brain: findings → archetype → slide plan ──────────────────────
    findings = extract_findings(df, metadata)
    # If a bundle is supplied (from the PACKAGE studio turn), use its archetype_id as the
    # override so all three surfaces — dashboard, presentation, memo — tell the same story.
    effective_override = archetype_override or (
        bundle.archetype_id if bundle is not None else None
    )
    archetype = resolve_archetype(effective_override, findings, metadata)
    blueprints = plan_slides(archetype, findings, metadata, profile, has_forecast)

    # ── Dispatch each blueprint to its builder ─────────────────────────────────
    slides: list[dict[str, Any]] = []
    emitted_bps: list[Any] = []   # blueprint per emitted slide (for visual intent)
    chart_idx = 0
    for bp in blueprints:
        slide: dict[str, Any] | None = None
        if bp.slide_type == "hero":
            slide = _build_hero_slide(archetype, findings, industry, ts_phrase, len(metadata.dimensions), today)
        elif bp.slide_type == "narrative":
            slide = _build_narrative_slide(archetype, findings, industry, ts_context)
        elif bp.slide_type == "stat":
            slide = _build_stat_slide(bp, df, metadata, measure_by_col, findings)
        elif bp.slide_type == "kpi":
            slide = _build_kpi_slide(bp, df, metadata, findings, profile, registry)
        elif bp.slide_type == "chart":
            slide = _build_chart_slide(bp, chart_idx, df, metadata)
            if slide is not None:
                chart_idx += 1
        elif bp.slide_type == "forecast":
            slide = _build_forecast_slide(df, metadata, profile, bundle)
        elif bp.slide_type == "insight":
            slide = _build_insight_slide(metadata, profile)
        elif bp.slide_type == "recommendation":
            slide = _build_recommendation_slide(metadata, industry)
        elif bp.slide_type == "summary":
            slide = _build_summary_slide(metadata, findings, industry)

        if slide is not None:
            # Stamp the rendering-density token so each slide can self-pace its layout.
            slide.setdefault("density", profile.density)
            slides.append(slide)
            emitted_bps.append(bp)

    # ── Visual Intent Layer: derive per-slide visual cognition from the plan ────
    # Deterministic; consumed by the frontend visual_cognition resolver so the
    # renderer derives intensity/hierarchy/pacing from cognition, not blindly.
    _total = len(slides)
    for _pos, (_slide, _bp) in enumerate(zip(slides, emitted_bps)):
        _slide["visualIntent"] = compute_visual_intent(
            _bp, archetype, profile.density, _pos, _total
        )

    # Phase 28 P5: when a shared AnalyticsBundle is present, its NarrativeArc becomes
    # AUTHORITATIVE for deck structure — the slides are re-sequenced into the three acts
    # (Situation → Complication → Resolution) with arc-driven section dividers. This makes
    # the deck read like a consulting narrative instead of a KPI/chart collection. Chart
    # selection is untouched; only ORDER and section framing change.
    if bundle is not None and getattr(bundle, "arc", None) is not None:
        slides = _apply_arc_structure(slides, bundle, plan)

    # Phase 29B.4: lead with conclusions — a decision slide (briefing → drivers → risks →
    # recommendations → forecast) sits right after the hero, BEFORE the chart/evidence slides.
    # Consumes the existing decisionLayer block; no chart generation changes.
    if bundle is not None:
        from decision_layer import decision_layer_block
        block = decision_layer_block(bundle, metric=metric)
        decision_slide = {
            "id": "decision", "type": "decision",
            "title": "What This Means", "subtitle": "Drivers, risks and recommended actions",
            "decision": block,
        }
        insert_at = 1 if slides else 0          # after the hero
        slides = slides[:insert_at] + [decision_slide] + slides[insert_at:]

    theme_block: dict[str, Any] = {"themeId": theme_id}
    if archetype.accent_shift:
        theme_block["accentOverride"] = archetype.accent_shift

    schema: dict[str, Any] = {
        "presentationId": presentation_id,
        "title": f"{industry} Analytics Report",        # LLM overrides
        "subtitle": archetype.hero_kicker,               # LLM overrides
        "theme": theme_block,
        "archetype": archetype.id,
        "verbosity": profile.level,
        "density": profile.density,
        "slideCount": len(slides),
        "slides": slides,
        "branding": {},
        "animations": {
            "transition": "fade",
            "duration": 300,
            "chartAnimations": True,
            "kpiReveal": True,
        },
        "speakerNotes": profile.include_contextual_analysis,
    }

    # Phase 26 S4: if a bundle was provided, embed the structured narrative arc and
    # executive insights directly in the schema so the frontend can render them and
    # the S7 consistency gate can read them without re-deriving.
    if bundle is not None:
        schema["narrativeArc"] = bundle.arc.model_dump()
        schema["executiveInsights"] = [i.model_dump() for i in bundle.insights[:10]]

    # Phase 28 S8: evidence-backed recommendations from the shared Recommendation Engine,
    # so the deck's "what to do" matches the dashboard and memo exactly.
    if plan is not None and getattr(plan, "recommendations", None):
        schema["recommendations"] = [r.model_dump() for r in plan.recommendations[:6]]

    # Phase 29B.4: decision-first consumption — attach the ordered decision block (Situation →
    # Drivers → Risks → Recommendations → Forecast → Evidence). The frontend renders the decision
    # slides up front, before the chart/evidence slides. No chart generation changes here.
    if bundle is not None:
        from decision_layer import decision_layer_block
        schema["decisionLayer"] = decision_layer_block(bundle, metric=metric)

    # Phase 31.3: integrity repair — first PRUNE any unknown-type or blank slide so none enters the
    # deck; then (Phase 31.2 S7) stamp the Headline·Evidence·Implication·Action contract from the
    # InsightGraph (slide-own only) and audit. Hero + section dividers are structural (no footer/audit).
    from insight_graph import prune_slides
    schema["slides"] = prune_slides(schema["slides"])
    schema["slideCount"] = len(schema["slides"])
    graph = getattr(bundle, "insight_graph", None) if bundle is not None else None
    if graph is not None:
        from insight_graph import enrich_slides, presentation_quality_audit
        schema["slides"] = enrich_slides(schema["slides"], graph)
        schema["presentationQualityAudit"] = presentation_quality_audit(schema["slides"])

    # Phase 29A.2: emit the rendered-figure manifest from the figureIds on KPI cards + forecast slide.
    if registry is not None:
        from intelligence_layer import stamp_rendered_figures
        stamp_rendered_figures(schema, registry)

    return schema


# ── LLM text slot-in ───────────────────────────────────────────────────────────

def slot_presentation_text(
    schema: dict[str, Any],
    results: dict[str, str],
    metadata: SemanticMetadata,
) -> None:
    """
    Overwrite natural-language fields in the assembled presentation schema
    with transformer-generated text in-place.
    Fields whose LLM call failed keep their fallback values.
    """
    if results.get("presentation_title"):
        schema["title"] = results["presentation_title"]
    if results.get("presentation_subtitle"):
        schema["subtitle"] = results["presentation_subtitle"]

    slides_by_id = {s["id"]: s for s in schema.get("slides", [])}

    # Hero — only upgrade description if LLM output is substantive and clean
    hero = slides_by_id.get("slide_hero")
    if hero:
        llm_hero = results.get("hero_narrative", "")
        if llm_hero and len(llm_hero) > 40 and not _COLUMN_ECHO_RE.search(llm_hero):
            hero["description"] = llm_hero
        if results.get("presentation_title"):
            hero["title"] = results["presentation_title"]
        if results.get("presentation_subtitle"):
            hero["subtitle"] = results["presentation_subtitle"]

    # KPI slide subtitle — only override if LLM output is substantive and clean
    kpi_slide = slides_by_id.get("slide_kpi")
    if kpi_slide:
        llm_kpi = results.get("kpi_slide_summary", "")
        if llm_kpi and len(llm_kpi) > 30 and not _COLUMN_ECHO_RE.search(llm_kpi):
            kpi_slide["subtitle"] = llm_kpi
        # else: keep the deterministic subtitle built in build_presentation_skeleton

    # Chart slide summaries — update summary only if LLM output passes quality gate
    # Reject outputs containing raw column-name patterns (word_word) — keep deterministic text
    for i in range(3):
        chart_slide = slides_by_id.get(f"slide_chart_{i}")
        if chart_slide:
            llm_summary = results.get(f"chart_slide_summary_{i}", "")
            if llm_summary and not _COLUMN_ECHO_RE.search(llm_summary):
                chart_slide["summary"] = llm_summary

    # Stat slide context line — quality gate matches hero
    stat_slide = slides_by_id.get("slide_stat")
    if stat_slide:
        llm_stat = results.get("stat_slide_context", "")
        if llm_stat and len(llm_stat) > 30 and not _COLUMN_ECHO_RE.search(llm_stat):
            stat_slide["context"] = llm_stat

    # Forecast slide summary — quality gate matches hero
    forecast_slide = slides_by_id.get("slide_forecast")
    if forecast_slide:
        llm_forecast = results.get("forecast_slide_summary", "")
        if llm_forecast and len(llm_forecast) > 30 and not _COLUMN_ECHO_RE.search(llm_forecast):
            forecast_slide["summary"] = llm_forecast

    # Narrative slide — only override if LLM output is substantive and clean
    narrative_slide = slides_by_id.get("slide_narrative")
    if narrative_slide:
        llm_narrative = results.get("narrative_slide_text", "")
        if llm_narrative and len(llm_narrative) > 60 and not _COLUMN_ECHO_RE.search(llm_narrative):
            narrative_slide["text"] = llm_narrative
        # else: keep the deterministic fallback built in build_presentation_skeleton

    # Recommendations slide — LLM override only if output passes quality gate
    # Keep deterministic signal-derived text if LLM echoes column names or is very short
    _STOP_WORDS = frozenset({"to", "and", "or", "for", "with", "in", "by", "of", "on", "at", "the", "a", "an"})
    recs_slide = slides_by_id.get("slide_recommendations")
    if recs_slide:
        recs = recs_slide.get("recommendations", [])
        for i, rec in enumerate(recs[:3]):
            llm_text = results.get(f"recommendation_{i}", "")
            if (
                llm_text
                and len(llm_text) > 60
                and not _COLUMN_ECHO_RE.search(llm_text)
            ):
                rec["description"] = llm_text
                # Build title: up to 7 words, trim trailing stop-words
                words = llm_text.split()[:7]
                while len(words) > 3 and words[-1].rstrip(".,;:").lower() in _STOP_WORDS:
                    words = words[:-1]
                rec["title"] = " ".join(words).rstrip(".,;:") if words else rec.get("title", f"Recommendation {i + 1}")
