"""
Typed output contracts for the semantic parser.
These models are the transformer's input context in Phase 9c Step 2.
"""

from __future__ import annotations
from enum import Enum
from pydantic import BaseModel, Field


# ── Enums ─────────────────────────────────────────────────────────────────────

class DataFrequency(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"
    IRREGULAR = "irregular"
    UNKNOWN = "unknown"


class AggregationStrategy(str, Enum):
    SUM = "SUM"
    AVG = "AVG"
    COUNT = "COUNT"
    MAX = "MAX"
    MIN = "MIN"


class FormatHint(str, Enum):
    CURRENCY = "currency"
    PERCENT = "percent"
    NUMBER = "number"
    COMPACT = "compact"
    RATIO = "ratio"


class ChartType(str, Enum):
    LINE = "line"
    BAR = "bar"
    STACKED_BAR = "stacked_bar"
    AREA = "area"
    PIE = "pie"
    DONUT = "donut"
    SCATTER = "scatter"
    HEATMAP = "heatmap"
    TREEMAP = "treemap"
    RADAR = "radar"
    FUNNEL = "funnel"


class NarrativeSignalType(str, Enum):
    GROWTH_LEADER = "growth_leader"
    DECLINE_RISK = "decline_risk"
    ANOMALY = "anomaly"
    OUTLIER_HIGH = "outlier_high"
    OUTLIER_LOW = "outlier_low"
    CORRELATION = "correlation"
    SEASONAL_PEAK = "seasonal_peak"
    TOP_PERFORMER = "top_performer"
    BOTTOM_PERFORMER = "bottom_performer"


# ── Per-column semantic models ─────────────────────────────────────────────────

class MeasureColumn(BaseModel):
    column: str
    confidence: float = Field(ge=0.0, le=1.0)
    aggregation: AggregationStrategy
    format_hint: FormatHint
    is_kpi_candidate: bool
    kpi_rank: int                       # 1 = most KPI-worthy; 0 = not a KPI
    variance_score: float               # std/mean ratio; higher = more "interesting"
    keyword_match: str | None           # which keyword triggered detection (e.g. "revenue")
    suggested_title: str                # human-readable label for UI (e.g. "Total Revenue")


class DimensionColumn(BaseModel):
    column: str
    confidence: float = Field(ge=0.0, le=1.0)
    cardinality: int                    # number of unique values
    cardinality_class: str              # "low" ≤8 | "medium" 9-30 | "high" >30
    is_geographic: bool
    is_categorical_filter: bool         # good for dropdown/multiselect filter
    keyword_match: str | None
    top_values: list[str]               # top-5 most frequent values


class TimeSeriesProfile(BaseModel):
    date_column: str
    frequency: DataFrequency
    record_count: int
    date_range_days: int
    has_gaps: bool
    gap_count: int
    is_forecast_ready: bool             # enough data + regular enough for Mamba
    seasonal: bool                      # autocorrelation at lag 12 > 0.5 for monthly data
    seasonality_strength: float | None  # 0.0-1.0; None if not detected


class ForecastCandidate(BaseModel):
    column: str
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str                         # human-readable e.g. "12 monthly points, low null rate"
    suggested_horizon: int              # steps ahead to forecast


class VizRecommendation(BaseModel):
    chart_type: ChartType
    x_column: str | None
    y_column: str | None
    group_by: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str                         # e.g. "temporal x-axis + single numeric → line chart"
    priority: int                       # 1 = highest priority chart to show


class ColumnCorrelation(BaseModel):
    column_a: str
    column_b: str
    pearson_r: float
    strength: str                       # "strong" |r|>0.7, "moderate" |r|>0.4, "weak"


class NarrativeSignal(BaseModel):
    signal_type: NarrativeSignalType
    column: str
    period: str | None                  # e.g. "Q4", "Dec 2024", "2024-11"
    magnitude: str | None               # e.g. "+31%", "-18%", "2.4×"
    value: float | None
    description: str                    # one-line human-readable signal


# ── Top-level output ───────────────────────────────────────────────────────────

class SemanticMetadata(BaseModel):
    dataset_id: str | None = None
    row_count: int
    column_count: int

    measures: list[MeasureColumn]
    dimensions: list[DimensionColumn]
    time_series: TimeSeriesProfile | None

    kpi_candidates: list[str]           # ordered list of column names, best first
    forecast_candidates: list[ForecastCandidate]

    viz_recommendations: list[VizRecommendation]
    correlations: list[ColumnCorrelation]
    narrative_signals: list[NarrativeSignal]

    industry_hint: str | None           # best-guess industry from column names
    parse_version: str = "1.0"
