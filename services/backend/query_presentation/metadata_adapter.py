"""
Semantic-model → (DataFrame, SemanticMetadata) adapter (Phase 20.5, slice 4).

The presentation builder is deeply (and correctly) wired to ``(df, SemanticMetadata)``
and runs its own findings→archetype→slide planning. Rather than fork that mature
engine, we *feed* it: this adapter materializes a small, **pre-aggregated** fact frame
from the semantic runtime plus a matching SemanticMetadata, so the existing builder
runs unchanged.

Metric-correctness is preserved by construction:
  * Only **additive** measures (incl additive derived like Profit) go into the frame's
    numeric columns — summing pre-aggregated additive rows yields correct totals, so the
    builder's ``compute_*`` helpers stay right.
  * **Ratios** (Margin %) are deliberately NOT summed; they enter as metric-aware
    ``narrative_signals`` (concentration/spread/trend from the cognition adapter), which
    the builder folds into its findings — so the narrative reasons about ratios without
    ever naively averaging them.
"""

from __future__ import annotations

import pandas as pd

from data_connectors.models import ConnectionConfig
from metric_engine.models import Additivity
from query_planner import OrderBy, QuerySpec, SortDir
from runtime_query_engine import default_engine
from runtime_query_engine.models import ModelBundle
from semantic_cognition_adapter import derive_findings, primary_time_dimension
from semantic_cognition_adapter import focus_dimensions as focus_dimensions_auto


def _lead(focus: list[str] | None, auto: list[str], cap: int) -> list[str]:
    ordered: list[str] = []
    for name in [*(focus or []), *auto]:
        if name not in ordered:
            ordered.append(name)
    return ordered[:cap]
from semantic_parser.models import (
    AggregationStrategy,
    ChartType,
    DataFrequency,
    DimensionColumn,
    FormatHint,
    ForecastCandidate,
    MeasureColumn,
    NarrativeSignal,
    NarrativeSignalType,
    SemanticMetadata,
    TimeSeriesProfile,
    VizRecommendation,
)

_FORMAT = {"currency": FormatHint.CURRENCY, "percent": FormatHint.PERCENT, "number": FormatHint.NUMBER}
_GRAIN_FREQ = {
    "day": DataFrequency.DAILY, "week": DataFrequency.WEEKLY, "month": DataFrequency.MONTHLY,
    "quarter": DataFrequency.QUARTERLY, "year": DataFrequency.YEARLY,
}
# Map cognition-adapter signal_type strings → SemanticParser's enum.
_SIGNAL_ENUM = {
    "top_performer": NarrativeSignalType.TOP_PERFORMER,
    "bottom_performer": NarrativeSignalType.BOTTOM_PERFORMER,
    "growth_leader": NarrativeSignalType.GROWTH_LEADER,
    "decline_risk": NarrativeSignalType.DECLINE_RISK,
    "outlier_high": NarrativeSignalType.OUTLIER_HIGH,
    "outlier_low": NarrativeSignalType.OUTLIER_LOW,
    "anomaly": NarrativeSignalType.ANOMALY,
    "correlation": NarrativeSignalType.CORRELATION,
    "seasonal_peak": NarrativeSignalType.SEASONAL_PEAK,
}


def build_frame_and_metadata(
    config: ConnectionConfig,
    time_grain: str = "month",
    focus_measures: list[str] | None = None,
    focus_dimensions: list[str] | None = None,
) -> tuple[pd.DataFrame, SemanticMetadata, str]:
    """Materialize (pre-aggregated df, SemanticMetadata, archetype_id) for the builder.

    Studio focus (``focus_measures``/``focus_dimensions``) leads measure/dimension
    ordering so the deck centres on what the prompt asked about."""
    bundle: ModelBundle = default_engine.get_bundle(config)
    model, catalog = bundle.model, bundle.catalog
    fb = derive_findings(config, time_grain=time_grain)

    time_dim = primary_time_dimension(model)
    dims = _lead(focus_dimensions, focus_dimensions_auto(model, 2), 3)
    additive = _additive_measures(model, catalog)
    # Lead additive measures with any focus measures that are themselves additive.
    if focus_measures:
        focus_add = [m for m in focus_measures if m in additive]
        additive = [*focus_add, *[m for m in additive if m not in focus_add]]
    if not additive:  # pathological: no additive measure — fall back to any measure
        additive = [m.name for e in model.entities for m in e.measures][:3]

    df = _materialize_frame(config, additive, time_dim, dims, time_grain)

    # Dataset size must reflect the SOURCE, not the pre-aggregated analytical frame
    # (which is only a handful of grouped rows — that is how "Dataset: 4 records" and
    # "0 records across 0 fields" reached the summary slide). Use the largest fact table.
    true_rows, true_cols = _source_size(bundle, df)

    metadata = SemanticMetadata(
        dataset_id=fb.source_name,
        row_count=true_rows,
        column_count=true_cols,
        measures=_measures(additive, catalog, fb),
        dimensions=_dimensions(dims, df),
        time_series=_time_series(df, time_dim, time_grain),
        kpi_candidates=list(additive),
        forecast_candidates=_forecast_candidates(additive, time_dim),
        viz_recommendations=_viz(additive, dims, time_dim),
        correlations=[],
        narrative_signals=_signals_from_findings(fb),
        industry_hint="Business",
    )
    return df, metadata, fb.archetype or "steady_state"


# ── dataset size ───────────────────────────────────────────────────────────────────

def _source_size(bundle, df) -> tuple[int, int]:
    """True (rows, columns) of the source — the largest fact table by row count, which
    is the dataset's analytical grain (e.g. order lines, race results). Falls back to the
    materialized frame only when the connector reports no counts (some warehouses)."""
    try:
        tables = [t for t in (bundle.source.tables or []) if (t.row_count or 0) > 0]
        if tables:
            primary = max(tables, key=lambda t: t.row_count or 0)
            return int(primary.row_count), int(len(primary.columns))
    except Exception:
        pass
    return int(len(df)), int(len(df.columns))


# ── frame ────────────────────────────────────────────────────────────────────────

def _materialize_frame(config, measures, time_dim, dims, grain) -> pd.DataFrame:
    group_dims = ([time_dim] if time_dim else []) + list(dims)
    if not group_dims:
        rows = _run(config, QuerySpec(measures=measures))
    else:
        order = [OrderBy(field=time_dim, direction=SortDir.ASC)] if time_dim else []
        rows = _run(config, QuerySpec(measures=measures, dimensions=group_dims,
                                      time_grain=grain, order_by=order))
    df = pd.DataFrame(rows)
    # Ensure numeric measure columns are floats for the compute_* helpers.
    for m in measures:
        if m in df.columns:
            df[m] = pd.to_numeric(df[m], errors="coerce")
    return df


def _additive_measures(model, catalog) -> list[str]:
    out: list[str] = []
    for e in model.entities:
        for m in e.measures:
            d = catalog.get(m.name)
            if d and d.additivity is Additivity.FULLY_ADDITIVE:
                out.append(m.name)
    for m in model.derived_metrics:
        d = catalog.get(m.name)
        if d and d.additivity is Additivity.FULLY_ADDITIVE and m.name not in out:
            out.append(m.name)
    return out[:5]


# ── metadata pieces ────────────────────────────────────────────────────────────────

def _measures(names, catalog, fb) -> list[MeasureColumn]:
    measures: list[MeasureColumn] = []
    for rank, name in enumerate(names, start=1):
        d = catalog.get(name)
        fmt = _FORMAT.get(d.format_hint if d else "number", FormatHint.NUMBER)
        measures.append(MeasureColumn(
            column=name, confidence=0.85, aggregation=AggregationStrategy.SUM,
            format_hint=fmt, is_kpi_candidate=True, kpi_rank=rank,
            variance_score=0.0, keyword_match=None, suggested_title=name,
        ))
    return measures


def _dimensions(dims, df) -> list[DimensionColumn]:
    out: list[DimensionColumn] = []
    for name in dims:
        if name not in df.columns:
            continue
        vals = df[name].dropna().astype(str)
        top = list(pd.Series(vals).value_counts().head(5).index)
        card = int(vals.nunique())
        out.append(DimensionColumn(
            column=name, confidence=0.85, cardinality=card,
            cardinality_class="low" if card <= 8 else ("medium" if card <= 30 else "high"),
            is_geographic=any(t in name.lower() for t in ("region", "country", "state", "city")),
            is_categorical_filter=card <= 30, keyword_match=None, top_values=top,
        ))
    return out


def _time_series(df, time_dim, grain) -> TimeSeriesProfile | None:
    if not time_dim or time_dim not in df.columns:
        return None
    dates = pd.to_datetime(df[time_dim], errors="coerce").dropna()
    if dates.empty:
        return None
    n_periods = int(dates.nunique())
    span = int((dates.max() - dates.min()).days)
    return TimeSeriesProfile(
        date_column=time_dim, frequency=_GRAIN_FREQ.get(grain, DataFrequency.MONTHLY),
        record_count=n_periods, date_range_days=span, has_gaps=False, gap_count=0,
        is_forecast_ready=n_periods >= 6, seasonal=False, seasonality_strength=None,
    )


def _forecast_candidates(measures, time_dim) -> list[ForecastCandidate]:
    if not time_dim or not measures:
        return []
    return [ForecastCandidate(
        column=measures[0], confidence=0.7,
        reason="additive measure with a regular time spine", suggested_horizon=6,
    )]


def _viz(measures, dims, time_dim) -> list[VizRecommendation]:
    out: list[VizRecommendation] = []
    if not measures:
        return out
    m0 = measures[0]
    if time_dim:
        out.append(VizRecommendation(chart_type=ChartType.LINE, x_column=time_dim, y_column=m0,
                                     group_by=None, confidence=0.9, reason="trend over time", priority=1))
    if dims:
        out.append(VizRecommendation(chart_type=ChartType.BAR, x_column=dims[0], y_column=m0,
                                     group_by=None, confidence=0.85, reason="breakdown by dimension", priority=2))
    if len(measures) > 1 and dims:
        out.append(VizRecommendation(chart_type=ChartType.BAR, x_column=dims[0], y_column=measures[1],
                                     group_by=None, confidence=0.8, reason="secondary measure breakdown", priority=3))
    if len(dims) > 1:
        out.append(VizRecommendation(chart_type=ChartType.BAR, x_column=dims[1], y_column=m0,
                                     group_by=None, confidence=0.78, reason="alternate breakdown", priority=4))
    return out


def _signals_from_findings(fb) -> list[NarrativeSignal]:
    signals: list[NarrativeSignal] = []
    for f in fb.findings:
        stype = f.signal_type or (
            "growth_leader" if f.severity == "positive"
            else "decline_risk" if f.severity == "negative" else "anomaly"
        )
        enum = _SIGNAL_ENUM.get(stype, NarrativeSignalType.ANOMALY)
        magnitude = f"{f.magnitude_pct:+.0f}%" if f.magnitude_pct is not None else None
        signals.append(NarrativeSignal(
            signal_type=enum, column=f.column, period=f.dimension,
            magnitude=magnitude, value=f.value_raw, description=f.detail,
        ))
    return signals


def _run(config, spec) -> list[dict]:
    try:
        return default_engine.run(config, spec).rows
    except Exception:
        return []
