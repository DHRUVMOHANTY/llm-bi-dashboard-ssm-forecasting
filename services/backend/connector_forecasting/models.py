"""
Connector-backed forecasting contracts (Phase 20.5, slice 3; spec req #5).

The unit is a :class:`ForecastSeries` — one time series (the whole measure, or one
segment when grouped) with its history, the SSM projection, and a confidence band.
A :class:`ConnectorForecastResult` carries one or many series (grouped forecasting),
the grain they were computed at, and metric-awareness warnings.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ForecastSeries(BaseModel):
    label: str | None = None              # segment value when grouped (e.g. "North"); None = overall
    historical: list[float] = Field(default_factory=list)
    history_labels: list[str] = Field(default_factory=list)
    forecast: list[float] = Field(default_factory=list)
    forecast_labels: list[str] = Field(default_factory=list)
    lower: list[float] = Field(default_factory=list)
    upper: list[float] = Field(default_factory=list)
    model: str = "unavailable"            # mamba | gru_fallback | damped_trend_fallback | unavailable
    note: str | None = None               # e.g. "series too short to forecast"


class ConnectorForecastResult(BaseModel):
    source_name: str
    measure: str
    group_by: str | None = None
    time_dimension: str | None = None
    time_grain: str = "month"
    horizon: int = 12
    series: list[ForecastSeries] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    cache_hit: bool = False
    result_version: str = "1.0"
